"""Database migration runner for BDS-001.

Reads numbered SQL files from the migrations/ directory, tracks applied
migrations in a schema_migrations table, and supports rollback by reversing
the applied list. Migration files must follow the naming convention:
  NNN_description.sql  (e.g. 001_core_tables.sql)
"""
from __future__ import annotations

import os
from pathlib import Path

import psycopg2

MIGRATIONS_DIR = Path(__file__).parent.parent.parent / "migrations"

BOOTSTRAP_SQL = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    id          SERIAL PRIMARY KEY,
    filename    TEXT NOT NULL UNIQUE,
    applied_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""


def _connect(dsn: str):
    return psycopg2.connect(dsn)


def _applied(conn) -> set[str]:
    with conn.cursor() as cur:
        cur.execute("SELECT filename FROM schema_migrations ORDER BY filename;")
        return {row[0] for row in cur.fetchall()}


def _pending(applied: set[str]) -> list[Path]:
    files = sorted(MIGRATIONS_DIR.glob("*.sql"))
    return [f for f in files if f.name not in applied]


def migrate(dsn: str) -> list[str]:
    """Apply all pending migrations. Returns list of applied filenames."""
    conn = _connect(dsn)
    try:
        with conn.cursor() as cur:
            cur.execute(BOOTSTRAP_SQL)
        conn.commit()

        applied = _applied(conn)
        pending = _pending(applied)

        ran: list[str] = []
        for migration in pending:
            sql = migration.read_text(encoding="utf-8")
            with conn.cursor() as cur:
                cur.execute(sql)
                cur.execute(
                    "INSERT INTO schema_migrations (filename) VALUES (%s);",
                    (migration.name,),
                )
            conn.commit()
            ran.append(migration.name)

        return ran
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def rollback_last(dsn: str) -> str | None:
    """Roll back the most recently applied migration (drops its tables).

    WARNING: This drops the tables — destructive. Use only in development.
    Returns the filename rolled back, or None if nothing to roll back.
    """
    conn = _connect(dsn)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT filename FROM schema_migrations ORDER BY filename DESC LIMIT 1;"
            )
            row = cur.fetchone()

        if not row:
            return None

        filename = row[0]
        rollback_path = MIGRATIONS_DIR / filename.replace(".sql", ".rollback.sql")
        if not rollback_path.exists():
            raise FileNotFoundError(
                f"No rollback file found for {filename}. "
                "Create a matching .rollback.sql file to enable rollback."
            )

        sql = rollback_path.read_text(encoding="utf-8")
        with conn.cursor() as cur:
            cur.execute(sql)
            cur.execute("DELETE FROM schema_migrations WHERE filename = %s;", (filename,))
        conn.commit()
        return filename
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def status(dsn: str) -> dict:
    """Return migration status: applied and pending lists."""
    conn = _connect(dsn)
    try:
        with conn.cursor() as cur:
            cur.execute(BOOTSTRAP_SQL)
        conn.commit()
        applied = _applied(conn)
        pending = [f.name for f in _pending(applied)]
        return {"applied": sorted(applied), "pending": pending}
    finally:
        conn.close()


if __name__ == "__main__":
    import sys
    from src.config import load_config

    cfg = load_config()
    command = sys.argv[1] if len(sys.argv) > 1 else "migrate"

    if command == "migrate":
        ran = migrate(cfg.postgres_dsn)
        if ran:
            for f in ran:
                print(f"  ✅ Applied: {f}")
        else:
            print("  ✓ No pending migrations.")
    elif command == "status":
        s = status(cfg.postgres_dsn)
        print("Applied:", s["applied"])
        print("Pending:", s["pending"])
    elif command == "rollback":
        rolled = rollback_last(cfg.postgres_dsn)
        print(f"  ↩ Rolled back: {rolled}" if rolled else "  Nothing to roll back.")
    else:
        print(f"Unknown command: {command}. Use migrate | status | rollback.")
        sys.exit(1)
