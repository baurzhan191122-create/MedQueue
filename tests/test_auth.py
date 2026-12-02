from conftest import PATIENT, csrf_from, login, register

from medqueue import create_app


def test_register_creates_account_and_logs_in(client):
    r = register(client)
    assert r.status_code == 302 and r.headers["Location"].endswith("/account")
    page = client.get("/account").get_data(as_text=True)
    assert "Бауыржан" in page and "+77771234567" in page


def test_password_is_hashed_not_stored(app, client):
    register(client)
    import sqlite3
    row = sqlite3.connect(app.config["DATABASE"]).execute(
        "SELECT password_hash FROM users WHERE login='+77771234567'").fetchone()
    assert PATIENT["password"] not in row[0] and row[0].startswith(("scrypt:", "pbkdf2:"))


def test_register_validation(client):
    assert "8 таңба" in register(client, password="short1").get_data(as_text=True)
    assert "әріп те, сан да" in register(client, password="onlyletters").get_data(as_text=True)
    assert "келісім" in register(client, consent=False).get_data(as_text=True)
    assert "+7 7XX" in register(client, phone="12345").get_data(as_text=True)


def test_duplicate_phone_rejected(client, app):
    register(client)
    other = app.test_client()
    assert register(other, name="Басқа Адам").status_code == 409


def test_login_logout(client, app):
    register(client)
    c = app.test_client()
    assert "қате" in login(c, password="Wrong2026").get_data(as_text=True)
    assert login(c).status_code == 302
    assert c.get("/account").status_code == 200
    token = csrf_from(c.get("/account").get_data(as_text=True))
    c.post("/logout", data={"csrf": token})
    assert c.get("/account").status_code == 302


def test_open_redirect_blocked(client):
    register(client)
    c = client
    token = csrf_from(c.get("/login").get_data(as_text=True))
    c.post("/logout", data={"csrf": token})
    token = csrf_from(c.get("/login").get_data(as_text=True))
    r = c.post("/login", data={"csrf": token, "phone": PATIENT["phone"], "password": PATIENT["password"],
                               "next": "//evil.example.com"})
    assert r.headers["Location"].endswith("/account")


def test_booking_requires_login(client):
    r = client.post("/api/appointments", json={"doctor_id": 1, "date": "2030-01-07", "time": "10:00"})
    assert r.status_code == 401


def test_booking_requires_csrf(patient):
    r = patient.post("/api/appointments", json={"doctor_id": 1, "date": "2030-01-07", "time": "10:00"})
    assert r.status_code == 400


def test_account_shows_and_cancels_only_own(book, patient, app):
    t = book().json["ticket"]
    assert t in patient.get("/account").get_data(as_text=True)
    stranger = app.test_client()
    register(stranger, name="Аружан Алменова", phone="+7 701 111 22 33")
    token = csrf_from(stranger.get("/account").get_data(as_text=True))
    stranger.post(f"/account/appointments/{t}/cancel", data={"csrf": token})
    assert t not in stranger.get("/account").get_data(as_text=True)
    assert "Күтілуде" in patient.get("/account").get_data(as_text=True)
    patient.post(f"/account/appointments/{t}/cancel", data={"csrf": patient.csrf})
    assert "Бас тартылды" in patient.get("/account").get_data(as_text=True)


def test_delete_account_removes_personal_data(book, patient, app):
    book()
    patient.post("/account/delete", data={"csrf": patient.csrf, "password": PATIENT["password"]})
    import sqlite3
    conn = sqlite3.connect(app.config["DATABASE"])
    assert conn.execute("SELECT COUNT(*) FROM users WHERE role='patient'").fetchone()[0] == 0
    assert conn.execute("SELECT patient, phone, status FROM appointments").fetchone() == ("Жойылған пайдаланушы", "", "cancelled")


def test_default_admin_exists_without_env(tmp_path):
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "d.db"), "ADMIN_PASSWORD": "", "RATELIMIT_ENABLED": False})
    c = app.test_client()
    token = csrf_from(c.get("/admin/login").get_data(as_text=True))
    r = c.post("/admin/login", data={"csrf": token, "login": "admin", "password": "admin2026"})
    assert r.status_code == 302
    assert "Әдепкі демо-құпиясөз" in c.get("/admin/").get_data(as_text=True)


def test_patient_cannot_open_admin(patient):
    assert patient.get("/admin/").status_code == 302
