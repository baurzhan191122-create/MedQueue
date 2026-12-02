"""Пациенттің аккаунты: тіркелу, кіру, шығу, жеке кабинет (ADR-007)."""

from __future__ import annotations

import sqlite3
from urllib.parse import urlparse

from flask import Blueprint, flash, redirect, render_template, request, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from . import clock
from .data import STATUS_LABELS, doctor_by_id
from .db import audit, get_db
from .security import (
    check_csrf,
    current_user,
    login_required,
    login_user,
    normalize_phone,
    password_problem,
    rate_limit,
    valid_name,
)

bp = Blueprint("auth", __name__)


@bp.app_context_processor
def _inject_user():
    return {"current_user": current_user()}

# Пайдаланушы табылмаса да хэш тексеріледі — жауап уақыты бойынша аккаунттың бар-жоғын білу қиындайды
_DUMMY_HASH = generate_password_hash("timing-equalizer-not-a-password")


def _safe_next(default: str) -> str:
    target = request.values.get("next", "")
    # Тек сол сайттың ішкі жолдары (open redirect-тен қорғау)
    if target.startswith("/") and not target.startswith("//") and not urlparse(target).netloc:
        return target
    return default


@bp.route("/register", methods=["GET", "POST"])
@rate_limit("register", 10)
def register():
    if current_user() and current_user()["role"] == "patient":
        return redirect(url_for("auth.account"))
    form = {"name": "", "phone": ""}
    if request.method == "POST":
        check_csrf()
        name = " ".join(request.form.get("name", "").split())
        phone = normalize_phone(request.form.get("phone", ""))
        password = request.form.get("password", "")
        form = {"name": name, "phone": request.form.get("phone", "")}
        error = None
        if not valid_name(name):
            error = "Аты-жөніңізді толық жазыңыз (тек әріптер, 3–80 таңба)."
        elif not phone:
            error = "Телефон нөмірі +7 7XX XXX XX XX форматында болуы керек."
        elif problem := password_problem(password):
            error = problem
        elif password != request.form.get("password2", ""):
            error = "Құпиясөздер сәйкес келмейді."
        elif request.form.get("consent") != "on":
            error = "Дербес деректерді өңдеуге келісім беру міндетті."
        if error:
            flash(error)
        else:
            db = get_db()
            stamp = clock.now().isoformat(timespec="seconds")
            try:
                cur = db.execute(
                    "INSERT INTO users (login, name, password_hash, role, consent_at, created_at, last_login_at)"
                    " VALUES (?, ?, ?, 'patient', ?, ?, ?)",
                    (phone, name, generate_password_hash(password), stamp, stamp, stamp))
            except sqlite3.IntegrityError:  # нөмір бос емес
                db.rollback()
                flash("Бұл телефон нөмірімен аккаунт бар. Кіріңіз.")
                return render_template("auth_register.html", form=form, login_url=url_for("auth.login")), 409
            audit(db, phone, "register")
            db.commit()
            login_user(cur.lastrowid, "patient")
            return redirect(_safe_next(url_for("auth.account")))
    return render_template("auth_register.html", form=form, next=request.values.get("next", ""))


@bp.route("/login", methods=["GET", "POST"])
@rate_limit("login", 10)
def login():
    phone_raw = ""
    if request.method == "POST":
        check_csrf()
        phone_raw = request.form.get("phone", "")
        phone = normalize_phone(phone_raw) or ""
        db = get_db()
        row = db.execute("SELECT id, password_hash FROM users WHERE login=? AND role='patient'", (phone,)).fetchone()
        ok = check_password_hash(row["password_hash"] if row else _DUMMY_HASH, request.form.get("password", ""))
        if row and ok:
            db.execute("UPDATE users SET last_login_at=? WHERE id=?", (clock.now().isoformat(timespec="seconds"), row["id"]))
            audit(db, phone, "login")
            db.commit()
            login_user(row["id"], "patient")
            return redirect(_safe_next(url_for("auth.account")))
        audit(db, "anonymous", "login_failed")
        db.commit()
        flash("Телефон нөмірі немесе құпиясөз қате.")
    return render_template("auth_login.html", phone=phone_raw, next=request.values.get("next", ""))


@bp.post("/logout")
def logout():
    check_csrf()
    from flask import session

    session.clear()
    return redirect(url_for("public.home"))


@bp.get("/account")
@login_required
def account():
    user = current_user()
    rows = get_db().execute(
        "SELECT * FROM appointments WHERE user_id=? ORDER BY visit_date DESC, visit_time DESC LIMIT 50", (user["id"],)
    ).fetchall()
    today = clock.today().isoformat()
    items = [dict(r) | {"doctor": (doctor_by_id(r["doctor_id"]) or {}).get("name", "?"),
                        "role": (doctor_by_id(r["doctor_id"]) or {}).get("role", ""),
                        "status_label": STATUS_LABELS.get(r["status"], r["status"]),
                        "upcoming": r["visit_date"] >= today and r["status"] in ("waiting", "called")}
             for r in rows]
    return render_template("account.html", user=user, items=items)


@bp.post("/account/appointments/<ticket>/cancel")
@login_required
def cancel(ticket: str):
    check_csrf()
    user = current_user()
    db = get_db()
    cur = db.execute(
        "UPDATE appointments SET status='cancelled', updated_at=? WHERE ticket=? AND user_id=? AND status='waiting'",
        (clock.now().isoformat(timespec="seconds"), ticket, user["id"]))
    if cur.rowcount:
        audit(db, user["login"], "cancel", ticket)
        db.commit()
        flash("Жазылудан бас тартылды, уақыт басқа пациентке босады.")
    else:
        flash("Жазылу табылмады немесе оның статусы өзгерген.")
    return redirect(url_for("auth.account"))


@bp.post("/account/delete")
@login_required
def delete_account():
    """Субъектінің деректерді жоюға құқығы: аккаунт жойылады, жазылулар иесіздендіріледі."""
    check_csrf()
    user = current_user()
    if not check_password_hash(get_db().execute("SELECT password_hash FROM users WHERE id=?", (user["id"],))
                               .fetchone()["password_hash"], request.form.get("password", "")):
        flash("Құпиясөз қате — аккаунт жойылмады.")
        return redirect(url_for("auth.account"))
    db = get_db()
    stamp = clock.now().isoformat(timespec="seconds")
    db.execute("UPDATE appointments SET status='cancelled', updated_at=? WHERE user_id=? AND status='waiting'",
               (stamp, user["id"]))
    db.execute("UPDATE appointments SET patient='Жойылған пайдаланушы', phone='', user_id=NULL WHERE user_id=?",
               (user["id"],))
    db.execute("DELETE FROM users WHERE id=?", (user["id"],))
    audit(db, "patient", "account_deleted", details=f"user_id={user['id']}")
    db.commit()
    from flask import session

    session.clear()
    flash("Аккаунтыңыз және дербес деректеріңіз жойылды.")
    return redirect(url_for("public.home"))
