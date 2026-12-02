"""Қауіпсіздік көмекшілері: rate limit, CSRF, HTTP-тақырыптар, дербес деректерді бүркемелеу."""

from __future__ import annotations

import hmac
import re
import secrets
import threading
import time
from collections import defaultdict, deque
from functools import wraps

from flask import abort, current_app, jsonify, request, session

# ---------- Rate limit (STRIDE: Denial of service / enumeration) ----------

_hits: dict[tuple[str, str], deque] = defaultdict(deque)
_lock = threading.Lock()


def client_ip() -> str:
    # Render/Nginx артында нақты IP X-Forwarded-For бірінші мәнінде болады
    forwarded = request.headers.get("X-Forwarded-For", "")
    return forwarded.split(",")[0].strip() or (request.remote_addr or "unknown")


def rate_limit(bucket: str, limit: int, window: int = 60):
    """Бір IP-ден `window` секунд ішінде `limit` сұраныстан артық болса — 429."""

    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if current_app.config.get("RATELIMIT_ENABLED", True):
                key = (bucket, client_ip())
                now = time.monotonic()
                with _lock:
                    q = _hits[key]
                    while q and now - q[0] > window:
                        q.popleft()
                    if len(q) >= limit:
                        resp = jsonify(error="Тым көп сұраныс. Бір минуттан кейін қайталаңыз.")
                        resp.status_code = 429
                        resp.headers["Retry-After"] = str(window)
                        return resp
                    q.append(now)
            return view(*args, **kwargs)

        return wrapped

    return decorator


def reset_rate_limits() -> None:
    with _lock:
        _hits.clear()


# ---------- CSRF (барлық POST формалары мен JSON сұраныстары үшін) ----------

def csrf_token() -> str:
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def check_csrf() -> None:
    sent = request.form.get("csrf") or request.headers.get("X-CSRF-Token", "")
    if not sent or not hmac.compare_digest(sent, session.get("csrf", "")):
        abort(400, description="CSRF токені жарамсыз")


# ---------- Аутентификация (ADR-007) ----------

def current_user() -> dict | None:
    """Сессиядағы пайдаланушы (бір сұраныс ішінде g-да кэштеледі)."""
    from flask import g

    from .db import get_db

    if "user" not in g:
        uid = session.get("uid")
        row = get_db().execute("SELECT id, login, name, role FROM users WHERE id=?", (uid,)).fetchone() if uid else None
        g.user = dict(row) if row else None
    return g.user


def login_user(user_id: int, role: str) -> None:
    session.clear()                     # session fixation-нан қорғау: кіргенде жаңа сессия
    session["uid"] = user_id
    session["role"] = role
    session.permanent = True


def _deny(message: str, endpoint: str):
    from flask import redirect, url_for

    if request.path.startswith("/api/"):
        return jsonify(error=message), 401
    return redirect(url_for(endpoint, next=request.path))


def login_required(view):
    """Тек кірген пациентке."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = current_user()
        if not user or user["role"] != "patient":
            return _deny("Жазылу үшін жеке кабинетке кіріңіз немесе тіркеліңіз.", "auth.login")
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = current_user()
        if not user or user["role"] != "admin":
            return _deny("Әкімші ретінде кіру қажет", "admin.login")
        return view(*args, **kwargs)

    return wrapped


def password_problem(password: str) -> str | None:
    if len(password) < 8:
        return "Құпиясөз кемінде 8 таңбадан тұруы керек."
    if len(password) > 128:
        return "Құпиясөз тым ұзын."
    if password.isdigit() or password.isalpha():
        return "Құпиясөзде әріп те, сан да болуы керек."
    return None


# ---------- HTTP қауіпсіздік тақырыптары ----------

CSP = (
    "default-src 'self'; "
    "style-src 'self' https://fonts.googleapis.com; "
    "font-src https://fonts.gstatic.com; "
    "img-src 'self' data:; "
    "script-src 'self'; "
    "connect-src 'self'; "
    "frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
)


def set_security_headers(resp):
    resp.headers.setdefault("Content-Security-Policy", CSP)
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Referrer-Policy", "same-origin")
    resp.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if request.path.startswith(("/api/", "/admin")):
        resp.headers["Cache-Control"] = "no-store"
    return resp


# ---------- Деректерді тексеру және бүркемелеу ----------

PHONE_DIGITS = re.compile(r"\D+")
# Қазақстандағы ұялы байланыс операторларының кодтары (Beeline, Kcell/Activ, Tele2/Altel)
KZ_MOBILE_CODES = {"700", "701", "702", "705", "706", "707", "708", "747", "771", "775", "776", "777", "778"}
NAME_RE = re.compile(r"^[A-Za-zА-Яа-яЁёӘәҒғҚқҢңӨөҰұҮүҺһІі\s'\-.]{3,80}$")


def normalize_phone(raw: str) -> str | None:
    """+7 7XX XXX XX XX форматына келтіреді. Қазақстандық мобильді нөмір болмаса — None."""
    digits = PHONE_DIGITS.sub("", raw or "")
    if len(digits) == 11 and digits[0] in "78":
        digits = "7" + digits[1:]
    elif len(digits) == 10:
        digits = "7" + digits
    if len(digits) != 11 or digits[1:4] not in KZ_MOBILE_CODES:
        return None
    return "+" + digits


def valid_name(name: str) -> bool:
    return bool(NAME_RE.match(name or "")) and len((name or "").strip()) >= 3


def mask_name(name: str) -> str:
    """«Аружан Алменова» → «Аружан А.» — кезек табло мен іздеуде толық аты көрсетілмейді."""
    parts = (name or "").split()
    if not parts:
        return ""
    return parts[0] + (" " + " ".join(p[0] + "." for p in parts[1:]) if len(parts) > 1 else "")


def mask_phone(phone: str) -> str:
    return phone[:4] + " *** ** " + phone[-2:] if phone and len(phone) >= 6 else "***"
