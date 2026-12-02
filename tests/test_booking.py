import datetime as dt

from conftest import next_workday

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


def test_phone_is_normalized(book, client):
    r = book(phone="8 (777) 123-45-67")
    assert r.status_code == 201
    items = client.post("/api/appointments/lookup", json={"phone": "+77771234567", "ticket": r.json["ticket"]}).json
    assert len(items) == 1


def test_taken_slot_becomes_busy_and_double_booking_rejected(book, client):
    assert book().status_code == 201
    r = book(patient="Аружан Алменова", phone="+77011112233")
    assert r.status_code == 409
    slots = client.get(f"/api/slots?doctor_id=1&date={next_workday()}").json["slots"]
    assert {s["time"]: s["free"] for s in slots}["10:00"] is False


def test_validation_errors(book):
    assert book(patient="A").status_code == 400
    assert book(patient="<script>alert(1)</script>").status_code == 400
    assert book(phone="12345").status_code == 400
    assert book(phone="+1 202 555 0101").status_code == 400
    assert book(consent=False).status_code == 400
    assert book(doctor_id=99).status_code == 400
    assert book(time="13:00").status_code == 400  # түскі үзіліс
    assert book(time="08:00").status_code == 400  # жұмыс уақытынан тыс
    assert book(date=(clock.today() - dt.timedelta(days=1)).isoformat()).status_code == 400
    assert book(date=(clock.today() + dt.timedelta(days=45)).isoformat()).status_code == 400


def test_non_json_body_rejected(client):
    assert client.post("/api/appointments", data="x", content_type="text/plain").status_code == 400


def test_lookup_requires_matching_ticket(book, client):
    t = book().json["ticket"]
    assert client.post("/api/appointments/lookup", json={"phone": "+77771234567"}).status_code == 400
    assert client.post("/api/appointments/lookup", json={"phone": "+77771234567", "ticket": "MQ-AAAAAA"}).status_code == 404
    assert client.post("/api/appointments/lookup", json={"phone": "+77019999999", "ticket": t}).status_code == 404


def test_lookup_masks_patient_name(book, client):
    t = book().json["ticket"]
    item = client.post("/api/appointments/lookup", json={"phone": "+77771234567", "ticket": t}).json[0]
    assert item["patient"] == "Бауыржан Т."
    assert "phone" not in item


def test_cancel_frees_slot(book, client):
    t = book().json["ticket"]
    assert client.post(f"/api/appointments/{t}/cancel", json={"phone": "+77011112233"}).status_code == 404
    assert client.post(f"/api/appointments/{t}/cancel", json={"phone": "+77771234567"}).status_code == 200
    assert client.post(f"/api/appointments/{t}/cancel", json={"phone": "+77771234567"}).status_code == 404
    assert book(patient="Аружан Алменова", phone="+77011112233").status_code == 201


def test_queue_board_hides_names(book, client):
    book()
    data = client.get(f"/api/queue?date={next_workday()}").json
    assert "Бауыржан" not in str(data) and "+7777" not in str(data)
    assert data["board"][0]["next"][0]["queue_no"] == "Т-03"
