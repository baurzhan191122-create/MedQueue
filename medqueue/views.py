"""Пациентке арналған беттер және JSON API."""

from __future__ import annotations

import datetime as dt
import secrets
import sqlite3

from flask import Blueprint, current_app, jsonify, render_template, request

from . import clock
from .data import ACTIVE_STATUSES, CLINICS, DOCTORS, MAX_DAYS_AHEAD, ROLES, STATUS_LABELS, day_slots, doctor_by_id, doctor_hours
from .db import audit, get_db
from .security import mask_name, normalize_phone, rate_limit, valid_name
from .triage import suggest_specialist

bp = Blueprint("public", __name__)

TICKET_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # 0/O, 1/I шатастырылмайды


def _error(message: str, status: int = 400):
    return jsonify(error=message), status


def _parse_day(raw: str) -> dt.date | None:
    try:
        return dt.date.fromisoformat(raw)
    except (TypeError, ValueError):
        return None


def _free_slots(doctor: dict, day: dt.date) -> list[dict]:
    taken = {
        r["visit_time"]
        for r in get_db().execute(
            f"SELECT visit_time FROM appointments WHERE doctor_id=? AND visit_date=? "
            f"AND status IN ({','.join('?' * len(ACTIVE_STATUSES))})",
            (doctor["id"], day.isoformat(), *ACTIVE_STATUSES),
        )
    }
    now = clock.now()
    result = []
    for t in day_slots(doctor, day):
        past = day == now.date() and t <= now.strftime("%H:%M")
        result.append({"time": t, "free": t not in taken and not past})
    return result


def _queue_no(doctor: dict, day: dt.date, time: str) -> str:
    """Кезек нөмірі = күндегі слоттың реттік нөмірі: «Т-07» (терапевт, 7-слот)."""
    return f"{doctor['prefix']}-{day_slots(doctor, day).index(time) + 1:02d}"


def _new_ticket() -> str:
    return "MQ-" + "".join(secrets.choice(TICKET_ALPHABET) for _ in range(6))


def _public_appointment(row: sqlite3.Row) -> dict:
    doctor = doctor_by_id(row["doctor_id"]) or {}
    return {
        "ticket": row["ticket"],
        "queue_no": row["queue_no"],
        "patient": mask_name(row["patient"]),
        "doctor": doctor.get("name", "Дәрігер"),
        "role": doctor.get("role", ""),
        "clinic": row["clinic"],
        "visit_date": row["visit_date"],
        "visit_time": row["visit_time"],
        "status": row["status"],
        "status_label": STATUS_LABELS.get(row["status"], row["status"]),
        "cancellable": row["status"] == "waiting",
    }


# ---------------- Беттер ----------------

@bp.get("/")
def home():
    doctors = [d | {"time": doctor_hours(d)} for d in DOCTORS]
    return render_template("index.html", doctors=doctors, clinics=CLINICS, roles=ROLES,
                           max_days=MAX_DAYS_AHEAD, retention_days=current_app.config["RETENTION_DAYS"])


@bp.get("/queue")
def queue_board():
    return render_template("queue.html", doctors=DOCTORS)


@bp.get("/privacy")
def privacy():
    return render_template("privacy.html", retention_days=current_app.config["RETENTION_DAYS"])


@bp.get("/healthz")
def healthz():
    """Uptime Kuma / Render health check үшін."""
    try:
        get_db().execute("SELECT 1").fetchone()
        db_state = "ok"
    except sqlite3.Error:
        db_state = "error"
    status = 200 if db_state == "ok" else 503
    return jsonify(status="ok" if status == 200 else "degraded", db=db_state,
                   version=current_app.config["APP_VERSION"], time=clock.now().isoformat(timespec="seconds")), status


# ---------------- API ----------------

@bp.get("/api/doctors")
def api_doctors():
    return jsonify([
        {k: d[k] for k in ("id", "name", "role", "clinic", "experience")} | {"hours": doctor_hours(d)}
        for d in DOCTORS
    ])


@bp.get("/api/slots")
@rate_limit("slots", 120)
def api_slots():
    doctor = doctor_by_id(request.args.get("doctor_id", type=int) or 0)
    day = _parse_day(request.args.get("date", ""))
    if not doctor or not day:
        return _error("Дәрігер мен күнді көрсетіңіз.")
    if day.weekday() >= 5:
        return jsonify(date=day.isoformat(), slots=[], note="Демалыс күні — қабылдау жоқ.")
    return jsonify(date=day.isoformat(), slots=_free_slots(doctor, day))


@bp.post("/api/appointments")
@rate_limit("book", 10)
def api_book():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return _error("Деректер форматы дұрыс емес.")

    patient = " ".join(str(data.get("patient", "")).split())
    phone = normalize_phone(str(data.get("phone", "")))
    try:
        doctor = doctor_by_id(int(data.get("doctor_id", 0)))
    except (TypeError, ValueError):
        doctor = None
    day = _parse_day(str(data.get("date", "")))
    time = str(data.get("time", ""))

    if not valid_name(patient):
        return _error("Аты-жөніңізді толық жазыңыз (тек әріптер, 3–80 таңба).")
    if not phone:
        return _error("Телефон нөмірі +7 7XX XXX XX XX форматында болуы керек.")
    if not doctor:
        return _error("Дәрігерді таңдаңыз.")
    if data.get("consent") is not True:
        return _error("Дербес деректерді өңдеуге келісім беру міндетті.")
    if not day:
        return _error("Күнді таңдаңыз.")
    today = clock.today()
    if day < today:
        return _error("Өткен күнге жазылуға болмайды.")
    if day > today + dt.timedelta(days=MAX_DAYS_AHEAD):
        return _error(f"Жазылу тек {MAX_DAYS_AHEAD} күн алға ашық.")
    slots = {s["time"]: s["free"] for s in _free_slots(doctor, day)}
    if time not in slots:
        return _error("Бұл уақытта дәрігер қабылдамайды.")
    if not slots[time]:
        return _error("Бұл уақыт бос емес немесе өтіп кетті. Басқа уақытты таңдаңыз.", 409)

    db = get_db()
    stamp = clock.now().isoformat(timespec="seconds")
    queue_no = _queue_no(doctor, day, time)
    for _ in range(5):
        ticket = _new_ticket()
        try:
            db.execute(
                "INSERT INTO appointments (ticket, queue_no, patient, phone, doctor_id, clinic, visit_date,"
                " visit_time, status, consent_at, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'waiting', ?, ?, ?)",
                (ticket, queue_no, patient, phone, doctor["id"], doctor["clinic"], day.isoformat(), time,
                 stamp, stamp, stamp),
            )
            audit(db, "patient", "book", ticket, f"doctor={doctor['id']} {day} {time}")
            db.commit()
            break
        except sqlite3.IntegrityError as exc:
            db.rollback()
            if "ux_active_slot" in str(exc) or "visit_time" in str(exc):
                return _error("Бұл уақытты жаңа ғана басқа пациент алды. Басқа уақытты таңдаңыз.", 409)
            continue  # талон коды қайталанды — қайта генерациялаймыз
    else:
        return _error("Талон жасау мүмкін болмады, қайталап көріңіз.", 500)

    return jsonify(ok=True, ticket=ticket, queue_no=queue_no, doctor=doctor["name"], role=doctor["role"],
                   clinic=doctor["clinic"], date=day.isoformat(), time=time), 201


@bp.post("/api/appointments/lookup")
@rate_limit("lookup", 10)
def api_lookup():
    """Жазылуларды көру үшін телефон + кез келген бір талон коды қажет (STRIDE: I — ақпараттың ашылуы)."""
    data = request.get_json(silent=True) or {}
    phone = normalize_phone(str(data.get("phone", "")))
    ticket = str(data.get("ticket", "")).strip().upper()
    if not phone or not ticket:
        return _error("Телефон нөмірі мен талон кодын енгізіңіз.")
    db = get_db()
    owner = db.execute("SELECT 1 FROM appointments WHERE phone=? AND ticket=?", (phone, ticket)).fetchone()
    if not owner:
        return _error("Мұндай телефон мен талон коды бар жазылу табылмады.", 404)
    rows = db.execute(
        "SELECT * FROM appointments WHERE phone=? ORDER BY visit_date DESC, visit_time DESC LIMIT 20", (phone,)
    ).fetchall()
    return jsonify([_public_appointment(r) for r in rows])


@bp.post("/api/appointments/<ticket>/cancel")
@rate_limit("cancel", 10)
def api_cancel(ticket: str):
    phone = normalize_phone(str((request.get_json(silent=True) or {}).get("phone", "")))
    if not phone:
        return _error("Телефон нөмірі дұрыс емес.")
    db = get_db()
    cur = db.execute(
        "UPDATE appointments SET status='cancelled', updated_at=? WHERE ticket=? AND phone=? AND status='waiting'",
        (clock.now().isoformat(timespec="seconds"), ticket.upper(), phone),
    )
    if not cur.rowcount:
        db.rollback()
        return _error("Жазылу табылмады немесе оның статусы өзгерген.", 404)
    audit(db, "patient", "cancel", ticket.upper())
    db.commit()
    return jsonify(ok=True)


@bp.get("/api/queue")
@rate_limit("queue", 120)
def api_queue():
    """Кезек таблосы: аты-жөнсіз, тек кезек нөмірлері."""
    day = _parse_day(request.args.get("date", "")) or clock.today()
    rows = get_db().execute(
        "SELECT doctor_id, queue_no, visit_time, status FROM appointments WHERE visit_date=? "
        "AND status IN ('waiting','called','done') ORDER BY visit_time", (day.isoformat(),)
    ).fetchall()
    board = []
    for d in DOCTORS:
        mine = [r for r in rows if r["doctor_id"] == d["id"]]
        called = [r["queue_no"] for r in mine if r["status"] == "called"]
        waiting = [r for r in mine if r["status"] == "waiting"]
        board.append({
            "doctor_id": d["id"], "doctor": d["name"], "role": d["role"], "clinic": d["clinic"],
            "current": called[-1] if called else None,
            "next": [{"queue_no": r["queue_no"], "time": r["visit_time"]} for r in waiting[:3]],
            "waiting": len(waiting),
            "done": sum(1 for r in mine if r["status"] == "done"),
        })
    return jsonify(date=day.isoformat(), updated=clock.now().strftime("%H:%M:%S"), board=board)


@bp.post("/api/triage")
@rate_limit("triage", 30)
def api_triage():
    text = str((request.get_json(silent=True) or {}).get("text", "")).strip()
    if len(text) < 5:
        return _error("Белгілерді кемінде бір сөйлеммен сипаттаңыз.")
    if len(text) > 500:
        return _error("Сипаттама 500 таңбадан аспауы керек.")
    result = suggest_specialist(text)
    # Мәтіннің өзі сақталмайды және логқа жазылмайды (ДД минимизациясы)
    if result["role"]:
        result["doctors"] = [{"id": d["id"], "name": d["name"]} for d in DOCTORS if d["role"] == result["role"]]
    return jsonify(result)
