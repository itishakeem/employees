"""PostgreSQL connection pool for BDS-001.

Provides a context-manager-based connection accessor built on psycopg2's
ThreadedConnectionPool so concurrent n8n HTTP node calls share a bounded pool.
"""
from __future__ import annotations

from contextlib import contextmanager
from typing import Generator

import psycopg2
from psycopg2 import pool as pg_pool

_pool: pg_pool.ThreadedConnectionPool | None = None


def init_pool(dsn: str, min_conn: int = 1, max_conn: int = 10) -> None:
    """Initialise the global connection pool. Call once at application startup."""
    global _pool
    _pool = pg_pool.ThreadedConnectionPool(min_conn, max_conn, dsn=dsn)


def _get_pool() -> pg_pool.ThreadedConnectionPool:
    if _pool is None:
        raise RuntimeError(
            "Database pool is not initialised. Call init_pool(dsn) first."
        )
    return _pool


@contextmanager
def get_connection() -> Generator:
    """Yield a psycopg2 connection, returning it to the pool on exit."""
    pool = _get_pool()
    conn = pool.getconn()
    try:
        yield conn
    except Exception:
        conn.rollback()
        raise
    else:
        conn.commit()
    finally:
        pool.putconn(conn)


def close_pool() -> None:
    """Close all connections. Call on application shutdown."""
    global _pool
    if _pool is not None:
        _pool.closeall()
        _pool = None


def health_check(dsn: str) -> bool:
    """Return True if the database is reachable. Used by quickstart Step 8."""
    try:
        conn = psycopg2.connect(dsn, connect_timeout=3)
        conn.close()
        return True
    except Exception:
        return False
