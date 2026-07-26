"""Shared fixtures for API integration tests.

These tests require a running PostgreSQL instance with all migrations applied.
The pool is initialised once per session so every auth_client fixture can call
get_connection() before making its first HTTP request.
"""
from __future__ import annotations

import pytest
from dotenv import load_dotenv

from src.config import load_config
from src.memory.db import init_pool


@pytest.fixture(scope="session", autouse=True)
def db_pool():
    """Initialise the psycopg2 connection pool for all API integration tests.

    Without this, fixtures that call get_connection() before the FastAPI
    lifespan runs will raise 'Database pool is not initialised'.

    Skips all API tests gracefully when PostgreSQL is unreachable so the
    broader suite (scenarios, unit, integration) continues to pass in CI
    environments without a live database.
    """
    load_dotenv()
    try:
        cfg = load_config()
        init_pool(cfg.postgres_dsn)
    except Exception as exc:
        pytest.skip(f"PostgreSQL unreachable — skipping API integration tests ({exc})")
    yield
