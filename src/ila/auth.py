"""Authentication and authorization utilities for ILA.

Provides password hashing via bcrypt, secure token generation, and session
helpers for role-based access control (student, teacher, admin).
"""

from __future__ import annotations

import secrets
from datetime import UTC, datetime, timedelta

import bcrypt

SESSION_DURATION_DAYS = 14
REMEMBER_ME_DAYS = 30


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt with a generated salt."""
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    if not plain_password or not hashed_password:
        return False
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            hashed_password.encode("utf-8"),
        )
    except Exception:
        return False


def generate_session_token() -> str:
    """Generate a secure, URL-safe session token."""
    return secrets.token_urlsafe(32)


def compute_expiration(remember_me: bool = False) -> str:
    """Compute the ISO-formatted UTC expiration timestamp for a session."""
    days = REMEMBER_ME_DAYS if remember_me else SESSION_DURATION_DAYS
    expires = datetime.now(UTC) + timedelta(days=days)
    return expires.isoformat(timespec="seconds")


def extract_token(
    ila_session: str | None = None,
    authorization: str | None = None,
) -> str | None:
    """Extract session token from Authorization Bearer header or cookie."""
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    if ila_session:
        return ila_session.strip()
    return None


#: Per-portal session cookies. A browser can then stay logged in as a teacher
#: in one window and as a student in another (cookies are shared per origin,
#: so one cookie for all portals made the second login evict the first).
PORTAL_COOKIE_NAMES = {
    "student": "ila_session_student",
    "teacher": "ila_session_teacher",
    "admin": "ila_session_admin",
}
LEGACY_COOKIE_NAME = "ila_session"


def cookie_name_for_role(role: str | None) -> str:
    """Cookie name a login for ``role`` should set."""
    return PORTAL_COOKIE_NAMES.get((role or "").strip().lower(), LEGACY_COOKIE_NAME)


def portal_from_path(path: str) -> str | None:
    for prefix, portal in (("/api/student", "student"), ("/api/teacher", "teacher"),
                           ("/api/admin", "admin")):
        if (path or "").startswith(prefix):
            return portal
    return None


def pick_session_cookie(cookies, path: str = "", portal_hint: str | None = None) -> str | None:
    """Choose the session cookie for a request.

    Order: explicit portal (header/query hint, then URL prefix) → legacy
    cookie (pre-upgrade sessions) → any per-portal cookie present.
    """
    portal = portal_hint if portal_hint in PORTAL_COOKIE_NAMES else portal_from_path(path)
    if portal:
        # Strict per-portal: never fall back to another portal's session,
        # otherwise a student window would inherit a teacher login.
        value = cookies.get(PORTAL_COOKIE_NAMES[portal])
        return value.strip() if value else None
    legacy = cookies.get(LEGACY_COOKIE_NAME)
    if legacy:
        return legacy.strip()
    for name in PORTAL_COOKIE_NAMES.values():
        value = cookies.get(name)
        if value:
            return value.strip()
    return None
