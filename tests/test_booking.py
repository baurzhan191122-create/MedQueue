import datetime as dt

from conftest import api_csrf, next_workday, register

from medqueue import clock


def test_slots_respect_schedule_and_lunch(client):
    day = next_workday()
    slots = client.get(f"/api/slots?doctor_id=1&date={day}").json["slots"]
    times = [s["time"] for s in slots]
    assert times[0] == "09:00" and times[-1] == "16:30"
    assert "13:00" not in times and "13:30" not in times
    assert len(times) == 14


def test_weekend_has_no_slots(client):
    d = clock.today()
    while d.weekday() != 5:
        d += dt.timedelta(days=1)
    assert client.get(f"/api/slots?doctor_id=1&date={d}").json["slots"] == []


def test_booking_success_returns_ticket_and_queue_no(book):
    r = book(time="10:00")
    assert r.status_code == 201
    assert r.json["ticket"].startswith("MQ-") and len(r.json["ticket"]) == 9
    assert r.json["queue_no"] == "Т-03"  # 09:00, 09:30, 10:00


def test_taken_slot_becomes_busy_and_double_booking_rejected(book, client, app):
    assert book().status_code == 201
    other = app.test_client()
    register(other, name="Аружан Алменова", phone="+7 701 111 22 33")
    r = other.post("/api/appointments", json={"doctor_id": 1, "date": next_workday().isoformat(), "time": "10:00"},
                   headers={"X-CSRF-Token": api_csrf(other)})
    assert r.status_code == 409
    slots = client.get(f"/api/slots?doctor_id=1&date={next_workday()}").json["slots"]
    assert {s["time"]: s["free"] for s in slots}["10:00"] is False


def test_one_booking_per_doctor_per_day(book):
    assert book(time="10:00").status_code == 201
    assert book(time="11:00").status_code == 409


def test_validation_errors(book):
    assert book(doctor_id=99).status_code == 400
    assert book(time="13:00").status_code == 400  # түскі үзіліс
    assert book(time="08:00").status_code == 400  # жұмыс уақытынан тыс
    assert book(date=(clock.today() - dt.timedelta(days=1)).isoformat()).status_code == 400
    assert book(date=(clock.today() + dt.timedelta(days=45)).isoformat()).status_code == 400


def test_non_json_body_rejected(patient):
    r = patient.post("/api/appointments", data="x", content_type="text/plain", headers={"X-CSRF-Token": patient.csrf})
    assert r.status_code == 400


def test_queue_board_hides_names(book, client):
    book()
    data = client.get(f"/api/queue?date={next_workday()}").json
    assert "Бауыржан" not in str(data) and "+7777" not in str(data)
    assert data["board"][0]["next"][0]["queue_no"] == "Т-03"
