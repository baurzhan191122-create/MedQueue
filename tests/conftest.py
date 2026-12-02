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


@pytest.fixture()
def book(client):
    def _book(**overrides):
        payload = {
            "patient": "Бауыржан Тоганасов",
            "phone": "+7 777 123 45 67",
            "doctor_id": 1,
            "date": next_workday().isoformat(),
            "time": "10:00",
            "consent": True,
        }
        payload.update(overrides)
        return client.post("/api/appointments", json=payload)
    return _book


def csrf_from(html: str) -> str:
    return re.search(r'name="csrf" value="([^"]+)"', html).group(1)


@pytest.fixture()
def admin(client):
    token = csrf_from(client.get("/admin/login").get_data(as_text=True))
    resp = client.post("/admin/login", data={"csrf": token, "password": ADMIN_PASSWORD})
    assert resp.status_code == 302
    page = client.get("/admin/").get_data(as_text=True)
    client.csrf = csrf_from(page)
    return client
