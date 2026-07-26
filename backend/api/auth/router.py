"""Authentication routes — login, logout, current operator."""
from __future__ import annotations

import os
from datetime import timedelta

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status

from api.auth.models import LoginRequest, LoginResponse, UserOut
from api.auth.service import (
    create_session,
    get_user_by_email,
    invalidate_session,
    verify_password,
    decode_jwt,
)
from api.deps import get_current_user
from api.models.shared import wrap_response

router = APIRouter(prefix="/auth", tags=["auth"])

_EXPIRE_HOURS = int(os.environ.get("JWT_EXPIRE_HOURS", "8"))
_SECURE_COOKIE = os.environ.get("COOKIE_SECURE", "true").lower() == "true"


@router.post("/login")
def login(body: LoginRequest, response: Response):
    """Authenticate an operator and set an httpOnly JWT cookie."""
    user = get_user_by_email(body.email)
    if not user or not verify_password(body.password, user["hashed_pw"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    _jti, token = create_session(str(user["id"]), _EXPIRE_HOURS)

    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        secure=_SECURE_COOKIE,
        samesite="lax",
        max_age=_EXPIRE_HOURS * 3600,
        path="/",
    )
    return wrap_response(
        LoginResponse(
            user_id=str(user["id"]),
            email=user["email"],
            role=user["role"],
        ).model_dump()
    )


@router.post("/logout")
def logout(response: Response, access_token: str | None = Cookie(default=None)):
    """Invalidate the current session server-side and clear the cookie."""
    if access_token:
        try:
            payload = decode_jwt(access_token)
            jti = payload.get("jti", "")
            if jti:
                invalidate_session(jti)
        except Exception:
            pass  # Always clear cookie even if token is malformed

    response.delete_cookie("access_token", path="/")
    return wrap_response({"message": "Logged out"})


@router.get("/me")
def me(current_user: dict = Depends(get_current_user)):
    """Return the authenticated operator's profile."""
    return wrap_response(
        UserOut(
            id=str(current_user["id"]),
            email=current_user["email"],
            role=current_user["role"],
            created_at=current_user["created_at"],
        ).model_dump(mode="json")
    )
