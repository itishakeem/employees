"""FastAPI dependency injection — database connections and current operator."""
from __future__ import annotations

from fastapi import Cookie, Depends, HTTPException, status
from jose import JWTError

from api.auth.service import decode_jwt, get_user_by_id, is_session_valid
from src.memory.db import get_connection


def get_db():
    """Yield a psycopg2 connection from the shared pool."""
    with get_connection() as conn:
        yield conn


def get_current_user(
    access_token: str | None = Cookie(default=None),
) -> dict:
    """Validate the JWT from the httpOnly cookie and return the operator dict.

    Raises HTTP 401 if the token is missing, invalid, expired, or revoked.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not access_token:
        raise credentials_exception
    try:
        payload = decode_jwt(access_token)
        user_id: str = payload.get("sub", "")
        jti: str = payload.get("jti", "")
        if not user_id or not jti:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    if not is_session_valid(jti):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or revoked",
        )

    user = get_user_by_id(user_id)
    if not user:
        raise credentials_exception
    return user
