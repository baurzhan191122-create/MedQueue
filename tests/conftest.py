import datetime as dt
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from medqueue import clock, create_app  # noqa: E402
from medqueue.security import reset_rate_limits  # noqa: E402

ADMIN_PASSWORD = "test-password"


def next_workday(offset: int = 1) -> dt.date:
    d = clock.today() + dt.timedelta(days=offset)
    while d.weekday() >= 5:
        d += dt.timedelta(days=1)
    return d


@pytest.fixture()
def app(tmp_path):
    reset_rate_limits()
    app = create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path / "test.db"),
        "ADMIN_PASSWORD": ADMIN_PASSWORD,
        "RATELIMIT_ENABLED": False,
        "SECRET_KEY": "test",
    })
    yield app


@pytest.fixture()
def client(app):
    return app.test_client()


def csrf_from(html: str) -> str:
    return re.search(r'name="(?:csrf|csrf-token)" (?:value|content)="([^"]+)"', html).group(1)


PATIENT = {"name": "Бауыржан Тоганасов", "phone": "+7 777 123 45 67", "password": "Parol2026"}


def register(client, name=PATIENT["name"], phone=PATIENT["phone"], password=PATIENT["password"], consent=True):
    token = csrf_from(client.get("/register").get_data(as_text=True))
    data = {"csrf": token, "name": name, "phone": phone, "password": password, "password2": password}
    if consent:
        data["consent"] = "on"
    return client.post("/register", data=data)


def login(client, phone=PATIENT["phone"], password=PATIENT["password"]):
    token = csrf_from(client.get("/login").get_data(as_text=True))
    return client.post("/login", data={"csrf": token, "phone": phone, "password": password})


def api_csrf(client) -> str:
    return csrf_from(client.get("/").get_data(as_text=True))


@pytest.fixture()
def patient(client):
    assert register(client).status_code == 302
    client.csrf = api_csrf(client)
    return client


@pytest.fixture()
def book(patient):
    def _book(**overrides):
        payload = {"doctor_id": 1, "date": next_workday().isoformat(), "time": "10:00"}
        payload.update(overrides)
        return patient.post("/api/appointments", json=payload, headers={"X-CSRF-Token": patient.csrf})
    return _book


@pytest.fixture()
def admin(app):
    c = app.test_client()
    token = csrf_from(c.get("/admin/login").get_data(as_text=True))
    resp = c.post("/admin/login", data={"csrf": token, "login": "admin", "password": ADMIN_PASSWORD})
    assert resp.status_code == 302, resp.get_data(as_text=True)[:300]
    c.csrf = csrf_from(c.get("/admin/").get_data(as_text=True))
    return c
