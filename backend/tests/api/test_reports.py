"""Integration tests for report endpoints (list, download)."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from api.main import app
from api.auth.service import hash_password
from src.memory.db import get_connection

client = TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def auth_client():
    email = "rpt-test@technova.ai"
    pw = "rpt-test-pw"
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO users (email, hashed_pw) VALUES (%s, %s) ON CONFLICT (email) DO NOTHING;",
                (email, hash_password(pw)),
            )
    client.post("/auth/login", json={"email": email, "password": pw})
    yield client
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM sessions WHERE user_id = (SELECT id FROM users WHERE email = %s);", (email,))
            cur.execute("DELETE FROM users WHERE email = %s;", (email,))


def test_list_reports_unauthenticated():
    resp = client.get("/api/reports")
    assert resp.status_code == 401


def test_list_reports_returns_array(auth_client):
    resp = auth_client.get("/api/reports")
    assert resp.status_code == 200
    assert isinstance(resp.json()["data"], list)


def test_get_report_not_found(auth_client):
    resp = auth_client.get("/api/reports/00000000-0000-0000-0000-000000000000")
    assert resp.status_code == 404


def test_download_report_not_found(auth_client):
    resp = auth_client.get("/api/reports/00000000-0000-0000-0000-000000000000/download")
    assert resp.status_code == 404
