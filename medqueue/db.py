"""SQLite қабаты: қосылу, схема, көшіру (migration) және деректерді сақтау мерзімі."""

from __future__ import annotations

import datetime as dt
import sqlite3

from flask import current_app, g

from . import clock

SCHEMA_VERSION = 3

SCHEMA = """
CREATE TABLE IF NOT EXISTS appointments (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket      TEXT    NOT NULL UNIQUE,
    queue_no    TEXT    NOT NULL,
    patient     TEXT    NOT NULL,
    phone       TEXT    NOT NULL,
    doctor_id   INTEGER NOT NULL,
    clinic      TEXT    NOT NULL,
    visit_date  TEXT    NOT NULL,
    visit_time  TEXT    NOT NULL,
    status      TEXT    NOT NULL DEFAULT 'waiting',
    consent_at  TEXT    NOT NULL,
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
);
-- Бір дәрігерге бір уақытқа тек бір белсенді жазылу (жарыс жағдайынан қорғау, INC-001)
CREATE UNIQUE INDEX IF NOT EXISTS ux_active_slot
    ON appointments (doctor_id, visit_date, visit_time)
    WHERE status IN ('waiting', 'called');
CREATE INDEX IF NOT EXISTS ix_phone ON appointments (phone);
CREATE INDEX IF NOT EXISTS ix_day ON appointments (visit_date, doctor_id);

-- v3: пациенттер мен әкімшілердің аккаунттары (ADR-007)
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    login         TEXT    NOT NULL UNIQUE,      -- пациент: +77XXXXXXXXX, әкімші: «admin»
    name          TEXT    NOT NULL,
    password_hash TEXT    NOT NULL,             -- werkzeug scrypt хэші, құпиясөздің өзі сақталмайды
    role          TEXT    NOT NULL CHECK (role IN ('patient', 'admin')),
    consent_at    TEXT,
    created_at    TEXT    NOT NULL,
    last_login_at TEXT
);

CREATE TABLE IF NOT EXISTS audit_log (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    at      TEXT NOT NULL,
    actor   TEXT NOT NULL,
    action  TEXT NOT NULL,
    ticket  TEXT,
    details TEXT
);
"""


def connect(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE"])
    return g.db


def close_db(_exc=None) -> None:
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(path: str, admin_password: str = "", default_admin_password: str = "admin2026") -> None:
    with connect(path) as conn:
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        if version < SCHEMA_VERSION:
            # v1 (бастапқы нұсқа) кестесінде queue_no/consent_at жоқ және статустар қазақша сақталған.
            # Оқу демосы болғандықтан ескі кесте резервтік атпен сақталып, жаңасы құрылады.
            cols = [r[1] for r in conn.execute("PRAGMA table_info(appointments)")]
            if cols and "queue_no" not in cols:
                backup = f"appointments_v1_backup_{dt.datetime.now():%Y%m%d%H%M%S}"
                conn.execute(f"ALTER TABLE appointments RENAME TO {backup}")
            conn.executescript(SCHEMA)
            # v2 → v3: жазылуды аккаунтқа байлау
            cols = [r[1] for r in conn.execute("PRAGMA table_info(appointments)")]
            if "user_id" not in cols:
                conn.execute("ALTER TABLE appointments ADD COLUMN user_id INTEGER REFERENCES users(id)")
            conn.execute("CREATE INDEX IF NOT EXISTS ix_user ON appointments (user_id)")
            conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        ensure_admin(conn, admin_password, default_admin_password)


def ensure_admin(conn: sqlite3.Connection, admin_password: str, default_password: str) -> None:
    """«admin» аккаунты әрдайым бар болады.

    MEDQUEUE_ADMIN_PASSWORD орнатылса — құпиясөз әр іске қосқанда сол мәнге келтіріледі (орта айнымалысы — ақиқат көзі).
    Орнатылмаса — бірінші іске қосқанда әдепкі демо-құпиясөз қойылады; оны панельде ауыстыру керек.
    """
    from werkzeug.security import generate_password_hash

    row = conn.execute("SELECT id FROM users WHERE login='admin'").fetchone()
    stamp = clock.now().isoformat(timespec="seconds")
    if row is None:
        conn.execute("INSERT INTO users (login, name, password_hash, role, created_at) VALUES ('admin', ?, ?, 'admin', ?)",
                     ("Тіркеу бөлімі", generate_password_hash(admin_password or default_password), stamp))
    elif admin_password:
        conn.execute("UPDATE users SET password_hash=? WHERE id=?", (generate_password_hash(admin_password), row[0]))
    conn.commit()


def purge_old(conn: sqlite3.Connection, retention_days: int) -> int:
    """Сақтау мерзімі өткен жазылуларды жояды (дербес деректерді минимизациялау)."""
    border = (clock.today() - dt.timedelta(days=retention_days)).isoformat()
    cur = conn.execute("DELETE FROM appointments WHERE visit_date < ?", (border,))
    conn.commit()
    return cur.rowcount


def audit(conn: sqlite3.Connection, actor: str, action: str, ticket: str | None = None,
          details: str | None = None) -> None:
    conn.execute(
        "INSERT INTO audit_log (at, actor, action, ticket, details) VALUES (?, ?, ?, ?, ?)",
        (clock.now().isoformat(timespec="seconds"), actor, action, ticket, details),
    )
