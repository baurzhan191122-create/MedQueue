"""SQLite қабаты: қосылу, схема, көшіру (migration) және деректерді сақтау мерзімі."""

from __future__ import annotations

import datetime as dt
import sqlite3

from flask import current_app, g

from . import clock

SCHEMA_VERSION = 2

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


def init_db(path: str) -> None:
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
            conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")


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
