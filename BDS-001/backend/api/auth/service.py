"""Authentication service — JWT creation/validation and password hashing.

JWT tokens are stored in httpOnly, Secure, SameSite=Lax cookies (ADR-005).
Server-side session revocation is enforced via the sessions table.
"""
from __future__ import annotations

import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from jose import JWTError, jwt
from passlib.context import CryptContext

from src.memory.db import get_connection
from src.utils.logging import get_logger

log = get_logger(__name__)

_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "change-me-in-production")
_ALGORITHM = "HS256"
_DEFAULT_EXPIRE_HOURS = int(os.environ.get("JWT_EXPIRE_HOURS", "8"))


# ---------------------------------------------------------------------------
# Password helpers
# ---------------------------------------------------------------------------

def hash_password(plain: str) -> str:
    return _pwd_context.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    return _pwd_context.verify(plain, hashed)


# ---------------------------------------------------------------------------
# JWT helpers
# ---------------------------------------------------------------------------

def create_jwt(user_id: str, jti: str, expires_delta: timedelta | None = None) -> str:
    """Create a signed JWT containing user_id and jti (session ID)."""
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(hours=_DEFAULT_EXPIRE_HOURS)
    )
    payload = {"sub": user_id, "jti": jti, "exp": expire}
    return jwt.encode(payload, _SECRET_KEY, algorithm=_ALGORITHM)


def decode_jwt(token: str) -> dict:
    """Decode and verify a JWT. Raises JWTError on invalid/expired tokens."""
    return jwt.decode(token, _SECRET_KEY, algorithms=[_ALGORITHM])


# ---------------------------------------------------------------------------
# Session management (PostgreSQL sessions table)
# ---------------------------------------------------------------------------

def create_session(user_id: str, expire_hours: int = _DEFAULT_EXPIRE_HOURS) -> tuple[str, str]:
    """Create a session row and return (jti, token)."""
    jti = str(uuid.uuid4())
    expires_at = datetime.now(timezone.utc) + timedelta(hours=expire_hours)
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO sessions (jti, user_id, expires_at) VALUES (%s, %s, %s);",
                (jti, user_id, expires_at),
            )
    token = create_jwt(user_id, jti, timedelta(hours=expire_hours))
    return jti, token


def is_session_valid(jti: str) -> bool:
    """Return True if the session exists and has not been invalidated."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT invalidated_at FROM sessions WHERE jti = %s;",
                (jti,),
            )
            row = cur.fetchone()
    if not row:
        return False
    return row[0] is None  # invalidated_at IS NULL → valid


def invalidate_session(jti: str) -> None:
    """Mark a session as invalidated (logout)."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE sessions SET invalidated_at = NOW() WHERE jti = %s;",
                (jti,),
            )
    log.info("Session invalidated", extra={"jti": jti})


# ---------------------------------------------------------------------------
# User lookups
# ---------------------------------------------------------------------------

def get_user_by_email(email: str) -> dict | None:
    """Return the user row for the given email, or None."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM users WHERE email = %s;", (email,))
            row = cur.fetchone()
            if not row:
                return None
            cols = [d[0] for d in cur.description]
            return dict(zip(cols, row))


def get_user_by_id(user_id: str) -> dict | None:
    """Return the user row for the given UUID, or None."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM users WHERE id = %s;", (user_id,))
            row = cur.fetchone()
            if not row:
                return None
            cols = [d[0] for d in cur.description]
            return dict(zip(cols, row))
