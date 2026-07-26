"""Integration tests for company endpoints (search, filter, sort)."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from api.main import app
from api.auth.service import hash_password
from src.memory.db import get_connection

client = TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def auth_client():
    email = "co-test@technova.ai"
    pw = "co-test-pw"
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


def test_list_companies_unauthenticated():
    resp = client.get("/api/companies")
    assert resp.status_code == 401


def test_list_companies_returns_array(auth_client):
    resp = auth_client.get("/api/companies")
    assert resp.status_code == 200
    assert isinstance(resp.json()["data"], list)


def test_list_companies_search(auth_client):
    resp = auth_client.get("/api/companies?q=nonexistent-xyz-123")
    assert resp.status_code == 200
    assert resp.json()["data"] == []


def test_list_companies_sort_options(auth_client):
    for sort in ["qualified_at", "priority_score", "confidence"]:
        resp = auth_client.get(f"/api/companies?sort={sort}")
        assert resp.status_code == 200


def test_get_company_not_found(auth_client):
    resp = auth_client.get("/api/companies/00000000-0000-0000-0000-000000000000")
    assert resp.status_code == 404
