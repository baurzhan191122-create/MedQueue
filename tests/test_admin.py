from conftest import csrf_from, next_workday


def test_wrong_password_and_csrf(client):
    token = csrf_from(client.get("/admin/login").get_data(as_text=True))
    r = client.post("/admin/login", data={"csrf": token, "login": "admin", "password": "wrong"})
    assert "қате" in r.get_data(as_text=True)
    assert client.post("/admin/login", data={"login": "admin", "password": "test-password"}).status_code == 400


def test_patients_page_and_password_change(admin, book):
    book()
    assert "Бауыржан Тоганасов" in admin.get("/admin/patients").get_data(as_text=True)
    r = admin.post("/admin/password", data={"csrf": admin.csrf, "current": "test-password", "new": "NewPass2026",
                                            "new2": "NewPass2026"})
    assert r.status_code == 302


def test_dashboard_requires_login(client):
    assert client.get("/admin/").status_code == 302
    assert client.get("/admin/export.csv").status_code == 302


def test_status_flow_and_queue_board(admin, book):
    t = book().json["ticket"]
    day = next_workday()
    r = admin.post(f"/admin/appointments/{t}/status", data={"csrf": admin.csrf, "status": "called"})
    assert r.status_code == 302
    assert admin.get(f"/api/queue?date={day}").json["board"][0]["current"] == "Т-03"
    admin.post(f"/admin/appointments/{t}/status", data={"csrf": admin.csrf, "status": "done"})
    page = admin.get(f"/admin/?date={day}").get_data(as_text=True)
    assert "Қабылданды" in page


def test_invalid_transition_is_refused(admin, book, patient):
    t = book().json["ticket"]
    patient.post(f"/account/appointments/{t}/cancel", data={"csrf": patient.csrf})
    admin.post(f"/admin/appointments/{t}/status", data={"csrf": admin.csrf, "status": "done"})
    page = admin.get(f"/admin/?date={next_workday()}").get_data(as_text=True)
    assert "Бас тартылды" in page


def test_status_change_requires_csrf(admin, book):
    t = book().json["ticket"]
    assert admin.post(f"/admin/appointments/{t}/status", data={"status": "called"}).status_code == 400


def test_export_and_audit(admin, book):
    book()
    csv_text = admin.get(f"/admin/export.csv?date={next_workday()}").get_data(as_text=True)
    assert "Бауыржан Тоганасов" in csv_text
    page = admin.get("/admin/").get_data(as_text=True)
    assert "export" in page and "admin_login" in page
