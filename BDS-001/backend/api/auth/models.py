"""Pydantic schemas and data models for operator authentication."""
from __future__ import annotations

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr


class LoginRequest(BaseModel):
    email: str
    password: str


class LoginResponse(BaseModel):
    user_id: str
    email: str
    role: str


class UserOut(BaseModel):
    id: str
    email: str
    role: str
    created_at: datetime


class SessionRecord(BaseModel):
    jti: str
    user_id: str
    expires_at: datetime
    invalidated_at: Optional[datetime] = None
