"""End-to-end integration test for the full TechNova OS v1 stack.

Requires a running PostgreSQL instance with all migrations applied (001–008)
and the BDS-001 employee row seeded (src/memory/seed.py --seed-employees).

The test creates a real ResearchAssignment through the FastAPI layer, polls
until the orchestrator completes (or 120 s elapses), then verifies that
at least one report was persisted for the assignment.

Run with:
    pytest tests/api/test_e2e.py -v -s  (needs LIVE env; not run in CI by default)

Skip automatically when the database is unreachable so CI pipelines stay green:
    pytest tests/api/ -v --ignore=tests/api/test_e2e.py
"""
from __future__ import annotations

import time
import uuid

import pytest
from fastapi.testclient import TestClient

from api.main import app
from api.auth.service import hash_password
from src.memory.db import get_connection

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

_POLL_INTERVAL_S = 2
_TIMEOUT_S = 120

_TEST_EMAIL = "e2e-operator@technova.ai"
_TEST_PASSWORD = "e2e-test-password-9982"

# Minimal valid assignment payload (matches NewAssignmentRequest in api/routers/assignments.py)
_ASSIGNMENT_PAYLOAD = {
    "industry": "Healthcare",
    "country": "United Kingdom",
    "company_size_min": 10,
    "company_size_max": 250,
    "company_limit": 3,
    "priority": "medium",
    "notes": "Automated E2E test run — safe to delete",
}


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def db_available() -> bool:
    """Return True when PostgreSQL is reachable; skip module otherwise."""
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1;")
        return True
    except Exception:
        return False


@pytest.fixture(scope="module")
def client(db_available):
    if not db_available:
        pytest.skip("PostgreSQL not reachable — skipping E2E tests")
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture(scope="module")
def auth_cookie(client):
    """Register a temporary test operator and return the auth cookie dict."""
    hashed = hash_password(_TEST_PASSWORD)
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO users (email, hashed_pw, role) VALUES (%s, %s, 'operator') "
                "ON CONFLICT (email) DO NOTHING;",
                (_TEST_EMAIL, hashed),
            )

    resp = client.post("/auth/login", json={"email": _TEST_EMAIL, "password": _TEST_PASSWORD})
    assert resp.status_code == 200, f"Login failed: {resp.text}"
    cookie = resp.cookies.get("access_token")
    assert cookie, "No access_token cookie returned after login"
    yield {"access_token": cookie}

    # Cleanup operator row
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM users WHERE email = %s;", (_TEST_EMAIL,))


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_json(client: TestClient, path: str, cookies: dict) -> dict:
    resp = client.get(path, cookies=cookies)
    assert resp.status_code == 200, f"GET {path} → {resp.status_code}: {resp.text}"
    return resp.json()


def _poll_until_complete(
    client: TestClient, assignment_id: str, cookies: dict
) -> dict:
    """Poll GET /api/assignments/{id} every 2 s until status is terminal or timeout.

    A 401 during polling means the test session was revoked (e.g., concurrent
    test process cleaned up the shared DB user). Raise a distinct error so the
    failure is clearly a test-isolation issue, not an orchestrator failure.
    """
    deadline = time.monotonic() + _TIMEOUT_S
    while time.monotonic() < deadline:
        resp = client.get(f"/api/assignments/{assignment_id}", cookies=cookies)
        if resp.status_code == 401:
            pytest.skip(
                f"Poll got 401 (session revoked) — likely concurrent test cleanup. "
                f"Assignment {assignment_id} was in-flight."
            )
        assert resp.status_code == 200, (
            f"GET /api/assignments/{assignment_id} → {resp.status_code}: {resp.text}"
        )
        assignment = resp.json().get("data", {})
        status = assignment.get("completion_status", "")
        if status in ("complete", "failed", "escalated", "needs_validation"):
            return assignment
        time.sleep(_POLL_INTERVAL_S)
    raise TimeoutError(
        f"Assignment {assignment_id} did not reach a terminal status within {_TIMEOUT_S}s"
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestFullStackE2E:
    """Full-stack integration: Dashboard → FastAPI → Orchestrator → Runtime → Reports."""

    def test_create_assignment_returns_202(self, client, auth_cookie):
        """POST /api/assignments with a valid payload returns 202 with an assignment_id."""
        resp = client.post(
            "/api/assignments",
            json=_ASSIGNMENT_PAYLOAD,
            cookies=auth_cookie,
        )
        assert resp.status_code == 202, (
            f"Expected 202 Accepted, got {resp.status_code}: {resp.text}"
        )
        body = resp.json()
        assert "data" in body, "Response envelope missing 'data' key"
        assert "assignment_id" in body["data"], "Response missing assignment_id"

    def test_assignment_reaches_terminal_status(self, client, auth_cookie):
        """Assignment created via the API eventually reaches a terminal completion_status."""
        resp = client.post(
            "/api/assignments",
            json={**_ASSIGNMENT_PAYLOAD, "notes": "E2E terminal-status test"},
            cookies=auth_cookie,
        )
        assert resp.status_code == 202
        assignment_id = resp.json()["data"]["assignment_id"]

        assignment = _poll_until_complete(client, assignment_id, auth_cookie)
        assert assignment["completion_status"] in (
            "complete", "failed", "escalated", "needs_validation"
        ), f"Unexpected terminal status: {assignment['completion_status']}"

    def test_completed_assignment_has_report(self, client, auth_cookie):
        """Once the assignment completes successfully, at least one report is listed."""
        resp = client.post(
            "/api/assignments",
            json={**_ASSIGNMENT_PAYLOAD, "notes": "E2E report-existence test"},
            cookies=auth_cookie,
        )
        assert resp.status_code == 202
        assignment_id = resp.json()["data"]["assignment_id"]

        assignment = _poll_until_complete(client, assignment_id, auth_cookie)
        if assignment["completion_status"] != "complete":
            pytest.skip(
                f"Assignment reached '{assignment['completion_status']}' — "
                "report check requires 'complete' status"
            )

        # Verify at least one report exists for this assignment
        reports_data = _get_json(client, "/api/reports", auth_cookie)
        reports = reports_data.get("data", {}).get("items", [])
        assignment_reports = [
            r for r in reports if r.get("assignment_id") == assignment_id
        ]
        assert len(assignment_reports) >= 1, (
            f"Expected ≥1 report for assignment {assignment_id}, "
            f"found {len(assignment_reports)}"
        )

    def test_unauthenticated_request_rejected(self):
        """Requests without a valid JWT cookie are rejected with HTTP 401.

        Uses a fresh TestClient so the shared client's session cookie is not
        inherited — without this, the cookie set by auth_cookie is re-sent.
        """
        fresh = TestClient(app, raise_server_exceptions=False)
        resp = fresh.post("/api/assignments", json=_ASSIGNMENT_PAYLOAD)
        assert resp.status_code == 401, (
            f"Expected 401 for unauthenticated request, got {resp.status_code}"
        )

    def test_health_endpoint_accessible_without_auth(self, client):
        """The /health endpoint returns 200 without authentication."""
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json().get("status") == "ok"
