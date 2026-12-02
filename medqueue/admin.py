"""Тіркеу бөлімінің (регистратура) панелі: күндік кезек, статустар, есеп, аудит."""

from __future__ import annotations

import csv
import io

from flask import Blueprint, Response, abort, current_app, flash, redirect, render_template, request, session, url_for

from . import clock
from .data import ALLOWED_TRANSITIONS, DOCTORS, STATUS_LABELS, doctor_by_id
from .db import audit, get_db, purge_old
from .security import admin_password_ok, admin_required, check_csrf, csrf_token, rate_limit

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.app_context_processor
def _inject():
    return {"csrf_token": csrf_token, "STATUS_LABELS": STATUS_LABELS}


@bp.route("/login", methods=["GET", "POST"])
@rate_limit("admin_login", 10)
def login():
    enabled = bool(current_app.config.get("ADMIN_PASSWORD"))
    if request.method == "POST":
        check_csrf()
        if admin_password_ok(request.form.get("password", "")):
            session.clear()
            session["admin"] = True
            session.permanent = True
            db = get_db()
            audit(db, "admin", "login")
            db.commit()
            return redirect(url_for("admin.dashboard"))
        db = get_db()
        audit(db, "anonymous", "login_failed")
        db.commit()
        flash("Құпиясөз қате.")
    return render_template("admin_login.html", enabled=enabled)


@bp.post("/logout")
@admin_required
def logout():
    check_csrf()
    session.clear()
    return redirect(url_for("public.home"))


def _filters():
    day = request.args.get("date") or clock.today().isoformat()
    doctor_id = request.args.get("doctor_id", type=int)
    return day, doctor_id


def _rows(day: str, doctor_id: int | None):
    sql = "SELECT * FROM appointments WHERE visit_date=?"
    params: list = [day]
    if doctor_id:
        sql += " AND doctor_id=?"
        params.append(doctor_id)
    return get_db().execute(sql + " ORDER BY visit_time, doctor_id", params).fetchall()


@bp.get("/")
@admin_required
def dashboard():
    day, doctor_id = _filters()
    rows = _rows(day, doctor_id)
    counts = {code: 0 for code in STATUS_LABELS}
    for r in rows:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    finished = counts["done"] + counts["no_show"]
    stats = {
        "total": len(rows),
        "counts": counts,
        "no_show_rate": round(counts["no_show"] / finished * 100) if finished else 0,
        "by_doctor": [
            {"name": d["name"], "role": d["role"],
             "n": sum(1 for r in rows if r["doctor_id"] == d["id"] and r["status"] != "cancelled")}
            for d in DOCTORS
        ],
    }
    audit_rows = get_db().execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT 15").fetchall()
    items = [dict(r) | {"doctor": (doctor_by_id(r["doctor_id"]) or {}).get("name", "?"),
                        "next": sorted(ALLOWED_TRANSITIONS.get(r["status"], ()))} for r in rows]
    return render_template("admin.html", day=day, doctor_id=doctor_id, doctors=DOCTORS, items=items,
                           stats=stats, audit_rows=audit_rows, retention=current_app.config["RETENTION_DAYS"])


@bp.post("/appointments/<ticket>/status")
@admin_required
def set_status(ticket: str):
    check_csrf()
    new = request.form.get("status", "")
    db = get_db()
    row = db.execute("SELECT status FROM appointments WHERE ticket=?", (ticket,)).fetchone()
    if not row:
        abort(404)
    if new not in ALLOWED_TRANSITIONS.get(row["status"], set()):
        flash(f"{STATUS_LABELS.get(row['status'])} → {STATUS_LABELS.get(new, new)} ауысуына болмайды.")
    else:
        if new == "called":
            # Бір дәрігерде бір уақытта тек бір «шақырылған» пациент болады
            doctor_id = db.execute("SELECT doctor_id, visit_date FROM appointments WHERE ticket=?", (ticket,)).fetchone()
            db.execute("UPDATE appointments SET status='done', updated_at=? WHERE doctor_id=? AND visit_date=? "
                       "AND status='called'", (clock.now().isoformat(timespec="seconds"), *doctor_id))
        db.execute("UPDATE appointments SET status=?, updated_at=? WHERE ticket=?",
                   (new, clock.now().isoformat(timespec="seconds"), ticket))
        audit(db, "admin", "status", ticket, f"{row['status']}→{new}")
        db.commit()
    return redirect(request.form.get("back") or url_for("admin.dashboard"))


@bp.get("/export.csv")
@admin_required
def export_csv():
    day, doctor_id = _filters()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Талон", "Кезек №", "Күні", "Уақыты", "Дәрігер", "Пациент", "Телефон", "Статус"])
    for r in _rows(day, doctor_id):
        writer.writerow([r["ticket"], r["queue_no"], r["visit_date"], r["visit_time"],
                         (doctor_by_id(r["doctor_id"]) or {}).get("name", "?"), r["patient"], r["phone"],
                         STATUS_LABELS.get(r["status"], r["status"])])
    db = get_db()
    audit(db, "admin", "export", details=f"date={day}")
    db.commit()
    return Response("﻿" + buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename=medqueue-{day}.csv"})


@bp.post("/purge")
@admin_required
def purge():
    check_csrf()
    db = get_db()
    n = purge_old(db, current_app.config["RETENTION_DAYS"])
    audit(db, "admin", "purge", details=f"deleted={n}")
    db.commit()
    flash(f"Сақтау мерзімі өткен {n} жазба жойылды.")
    return redirect(url_for("admin.dashboard"))
