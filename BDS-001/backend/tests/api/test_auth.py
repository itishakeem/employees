"""Integration tests for authentication endpoints.

These tests require a running PostgreSQL instance with migrations applied.
Run with: pytest tests/api/test_auth.py -v
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from api.main import app
from api.auth.service import hash_password
from src.memory.db import get_connection

client = TestClient(app, raise_server_exceptions=False)


@pytest.fixture(autouse=True)
def create_test_user():
    """Insert a test operator account and remove it after the test."""
    email = "test-operator@technova.ai"
    password = "test-password-123"
    hashed = hash_password(password)
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO users (email, hashed_pw, role) VALUES (%s, %s, 'operator') ON CONFLICT (email) DO NOTHING;",
                (email, hashed),
            )
    yield {"email": email, "password": password}
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM sessions WHERE user_id = (SELECT id FROM users WHERE email = %s);", (email,))
            cur.execute("DELETE FROM users WHERE email = %s;", (email,))


def test_login_success(create_test_user):
    resp = client.post("/auth/login", json={
        "email": create_test_user["email"],
        "password": create_test_user["password"],
    })
    assert resp.status_code == 200
    body = resp.json()
    assert body["data"]["email"] == create_test_user["email"]
    assert "access_token" in resp.cookies


def test_login_wrong_password(create_test_user):
    resp = client.post("/auth/login", json={
        "email": create_test_user["email"],
        "password": "wrong-password",
    })
    assert resp.status_code == 401


def test_login_unknown_email():
    resp = client.post("/auth/login", json={
        "email": "nobody@technova.ai",
        "password": "anything",
    })
    assert resp.status_code == 401


def test_me_requires_auth():
    resp = client.get("/auth/me")
    assert resp.status_code == 401


def test_me_with_valid_session(create_test_user):
    login = client.post("/auth/login", json={
        "email": create_test_user["email"],
        "password": create_test_user["password"],
    })
    assert login.status_code == 200
    resp = client.get("/auth/me")
    assert resp.status_code == 200
    assert resp.json()["data"]["email"] == create_test_user["email"]


def test_logout_clears_session(create_test_user):
    client.post("/auth/login", json={
        "email": create_test_user["email"],
        "password": create_test_user["password"],
    })
    logout = client.post("/auth/logout")
    assert logout.status_code == 200
    # After logout, /auth/me should return 401
    resp = client.get("/auth/me")
    assert resp.status_code == 401
