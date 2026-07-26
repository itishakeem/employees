"""Digital Employee Library seed script for BDS-001.

Reads data/digital-employee-library.json and upserts all entries into the
digital_employee_library table. Safe to re-run (idempotent upsert).

Usage:
    python -m src.memory.seed
    python -m src.memory.seed --file path/to/custom-library.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from src.config import load_config
from src.memory.db import init_pool, get_connection
from src.memory.longterm import LongTermMemory

_DEFAULT_FILE = Path(__file__).parent.parent.parent / "data" / "digital-employee-library.json"


def seed(library_path: Path) -> int:
    """Upsert all Digital Employee records. Returns count upserted."""
    if not library_path.exists():
        print(f"  ✗ Library file not found: {library_path}", file=sys.stderr)
        print("    Create data/digital-employee-library.json to seed the DE Library.", file=sys.stderr)
        return 0

    records = json.loads(library_path.read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise ValueError("digital-employee-library.json must be a JSON array of DE objects.")

    mem = LongTermMemory()
    for record in records:
        mem.upsert_digital_employee(record)

    return len(records)


def _create_longterm_kv_table_if_missing() -> None:
    """Ensure the generic longterm_kv and semantic_kv tables exist.

    These are not in the numbered migrations (they're utility tables for
    the MemoryLayer generic read/write interface) so they're created here.
    """
    ddl = """
    CREATE TABLE IF NOT EXISTS longterm_kv (
        key         TEXT PRIMARY KEY,
        value       JSONB NOT NULL,
        updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    CREATE TABLE IF NOT EXISTS semantic_kv (
        key         TEXT PRIMARY KEY,
        value       JSONB NOT NULL,
        updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(ddl)


def seed_employee_registry() -> None:
    """Ensure the digital_employees registry contains BDS-001.

    This is idempotent — INSERT ON CONFLICT DO NOTHING means it is safe
    to call on every startup or migration run.
    """
    sql = """
    INSERT INTO digital_employees (id, name, mission, status, responsibilities)
    VALUES (
        'bds-001',
        'Business Discovery Specialist',
        'To discover, analyze, and understand businesses before TechNova initiates '
        'contact, enabling personalized, consultative, and value-driven sales '
        'conversations through accurate business intelligence.',
        'active',
        ARRAY[
            'Discover target companies matching the current Ideal Customer Profile (ICP).',
            'Research and understand business operations.',
            'Identify decision makers from publicly available information.',
            'Analyze workflows, bottlenecks, and repetitive processes.',
            'Evaluate AI and Digital Employee opportunities.',
            'Estimate ROI for identified opportunities.',
            'Produce Business Discovery Reports.',
            'Maintain discovery memory and contribute to weekly/monthly summaries.'
        ]
    )
    ON CONFLICT (id) DO NOTHING;
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
    print("  ✅ digital_employees registry: BDS-001 row ensured.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed BDS-001 Digital Employee Library")
    parser.add_argument("--file", type=Path, default=_DEFAULT_FILE)
    parser.add_argument(
        "--registry",
        action="store_true",
        help="Also seed the digital_employees registry table (requires migration 008).",
    )
    args = parser.parse_args()

    cfg = load_config()
    init_pool(cfg.postgres_dsn)
    _create_longterm_kv_table_if_missing()

    count = seed(args.file)
    if count:
        print(f"  ✅ Seeded {count} Digital Employee records from {args.file}")
    else:
        sys.exit(1)

    if args.registry:
        seed_employee_registry()
