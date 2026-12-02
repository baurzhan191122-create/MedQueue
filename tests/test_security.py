import datetime as dt
import sqlite3

import pytest

from medqueue import create_app, db
from medqueue.security import mask_name, normalize_phone, reset_rate_limits


@pytest.mark.parametrize("raw,expected", [
    ("+7 777 123 45 67", "+77771234567"),
    ("87771234567", "+77771234567"),
    ("7771234567", "+77771234567"),
    ("+7 (701) 111-22-33", "+77011112233"),
    ("+7 727 123 45 67", None),   # қалалық нөмір — мобильді емес
    ("12345", None),
    ("", None),
])
def test_normalize_phone(raw, expected):
    assert normalize_phone(raw) == expected


def test_mask_name():
    assert mask_name("Аружан Алменова") == "Аружан А."
    assert mask_name("Бауыржан") == "Бауыржан"


def test_rate_limit_on_booking(tmp_path):
    reset_rate_limits()
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "r.db"), "RATELIMIT_ENABLED": True})
    c = app.test_client()
    codes = [c.post("/api/appointments/lookup", json={}).status_code for _ in range(12)]
    assert codes[:10] == [400] * 10
    assert codes[10] == 429
    reset_rate_limits()


def test_unique_index_blocks_race_condition(tmp_path):
    path = str(tmp_path / "u.db")
    db.init_db(path)
    conn = db.connect(path)
    row = ("Т-01", "Тест Тестов", "+77770000000", 1, "К", "2030-01-07", "09:00", "waiting", "x", "x", "x")
    conn.execute("INSERT INTO appointments (ticket, queue_no, patient, phone, doctor_id, clinic, visit_date, visit_time,"
                 " status, consent_at, created_at, updated_at) VALUES ('MQ-1', ?,?,?,?,?,?,?,?,?,?,?)", row)
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO appointments (ticket, queue_no, patient, phone, doctor_id, clinic, visit_date, visit_time,"
                     " status, consent_at, created_at, updated_at) VALUES ('MQ-2', ?,?,?,?,?,?,?,?,?,?,?)", row)


def test_purge_removes_old_records(tmp_path):
    path = str(tmp_path / "p.db")
    db.init_db(path)
    conn = db.connect(path)
    old = (dt.date.today() - dt.timedelta(days=200)).isoformat()
    conn.execute("INSERT INTO appointments (ticket, queue_no, patient, phone, doctor_id, clinic, visit_date, visit_time,"
                 " status, consent_at, created_at, updated_at) VALUES ('MQ-OLD','Т-01','A B','+77770000000',1,'K',?,"
                 "'09:00','done','x','x','x')", (old,))
    conn.commit()
    assert db.purge_old(conn, 90) == 1


def test_migration_from_v1_schema(tmp_path):
    path = str(tmp_path / "v1.db")
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE appointments (id INTEGER PRIMARY KEY, patient TEXT, phone TEXT, doctor_id INTEGER,"
                 " clinic TEXT, visit_date TEXT, visit_time TEXT, ticket TEXT, status TEXT, created_at TEXT)")
    conn.commit()
    conn.close()
    db.init_db(path)
    conn = sqlite3.connect(path)
    cols = [r[1] for r in conn.execute("PRAGMA table_info(appointments)")]
    assert "queue_no" in cols
    tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    assert any(t.startswith("appointments_v1_backup") for t in tables)
