"""MedQueue KZ — онлайн жазылу және электрондық кезек (оқу жобасы)."""

from __future__ import annotations

import json
import logging
import os
import secrets
import sys
import time
from pathlib import Path

from flask import Flask, g, request

from . import db
from .security import set_security_headers

__version__ = "1.3.0"

ROOT = Path(__file__).resolve().parent.parent


def _configure_logging(app: Flask) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(message)s"))
    app.logger.handlers[:] = [handler]
    app.logger.setLevel(logging.INFO)

    @app.before_request
    def _start_timer():
        g._t0 = time.perf_counter()

    @app.after_request
    def _log_request(resp):
        # Құрылымдық JSON-лог. Query string жазылмайды — онда телефон нөмірі болуы мүмкін (ДД).
        if not request.path.startswith("/static/"):
            app.logger.info(json.dumps({
                "event": "request",
                "method": request.method,
                "path": request.path,
                "status": resp.status_code,
                "ms": round((time.perf_counter() - g.get("_t0", time.perf_counter())) * 1000, 1),
            }, ensure_ascii=False))
        return resp


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__, template_folder=str(ROOT / "templates"), static_folder=str(ROOT / "static"))

    secret = os.environ.get("MEDQUEUE_SECRET_KEY")
    app.config.update(
        SECRET_KEY=secret or secrets.token_hex(32),
        DATABASE=os.environ.get("MEDQUEUE_DB", str(ROOT / "medqueue.db")),
        ADMIN_PASSWORD=os.environ.get("MEDQUEUE_ADMIN_PASSWORD", ""),
        DEFAULT_ADMIN_PASSWORD="admin2026",  # тек env орнатылмаған демо үшін; панель ауыстыруды талап етеді
        RETENTION_DAYS=int(os.environ.get("MEDQUEUE_RETENTION_DAYS", "90")),
        RATELIMIT_ENABLED=os.environ.get("MEDQUEUE_RATELIMIT", "1") == "1",
        APP_VERSION=os.environ.get("RENDER_GIT_COMMIT", os.environ.get("GIT_SHA", __version__))[:12],
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("MEDQUEUE_SECURE_COOKIES", "0") == "1",
        PERMANENT_SESSION_LIFETIME=60 * 60 * 8,
        MAX_CONTENT_LENGTH=32 * 1024,
        JSON_AS_ASCII=False,
    )
    if test_config:
        app.config.update(test_config)

    _configure_logging(app)
    if not secret and not app.testing:
        warning = "MEDQUEUE_SECRET_KEY орнатылмаған — сессиялар қайта іске қосқанда жойылады"
        app.logger.warning(json.dumps({"event": "config", "warning": warning}, ensure_ascii=False))

    db.init_db(app.config["DATABASE"], app.config["ADMIN_PASSWORD"], app.config["DEFAULT_ADMIN_PASSWORD"])
    with db.connect(app.config["DATABASE"]) as conn:
        db.purge_old(conn, app.config["RETENTION_DAYS"])

    app.teardown_appcontext(db.close_db)
    app.after_request(set_security_headers)

    from .admin import bp as admin_bp
    from .auth import bp as auth_bp
    from .views import bp as public_bp

    app.register_blueprint(public_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    return app
