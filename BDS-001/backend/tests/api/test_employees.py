"""Integration tests for employee registry endpoints."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from api.main import app
from api.auth.service import hash_password
from src.memory.db import get_connection

client = TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def auth_client():
    """Return a TestClient authenticated as a test operator."""
    email = "emp-test@technova.ai"
    pw = "emp-test-pw"
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO users (email, hashed_pw, role) VALUES (%s, %s, 'operator') ON CONFLICT (email) DO NOTHING;",
                (email, hash_password(pw)),
            )
    client.post("/auth/login", json={"email": email, "password": pw})
    yield client
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM sessions WHERE user_id = (SELECT id FROM users WHERE email = %s);", (email,))
            cur.execute("DELETE FROM users WHERE email = %s;", (email,))


def test_list_employees_unauthenticated():
    resp = client.get("/api/employees")
    assert resp.status_code == 401


def test_list_employees_returns_bds001(auth_client):
    resp = auth_client.get("/api/employees")
    assert resp.status_code == 200
    employees = resp.json()["data"]
    ids = [e["id"] for e in employees]
    assert "bds-001" in ids


def test_get_employee_bds001(auth_client):
    resp = auth_client.get("/api/employees/bds-001")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["id"] == "bds-001"
    assert "memory_summary" in data
    assert "recent_reports" in data
    assert isinstance(data["responsibilities"], list)


def test_get_employee_not_found(auth_client):
    resp = auth_client.get("/api/employees/does-not-exist")
    assert resp.status_code == 404
