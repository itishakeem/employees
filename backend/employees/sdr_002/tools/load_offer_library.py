"""CLI script: upsert offer-library.json into the sdr_knowledge table.

Usage:
    python -m employees.sdr_002.tools.load_offer_library
    python -m employees.sdr_002.tools.load_offer_library --path /custom/path/offer-library.json

Run after applying migration 014_sdr_knowledge.sql and whenever the library is updated.
Existing rows are updated in-place; no orphan rows are removed automatically.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

_DEFAULT_PATH = Path(__file__).parent.parent / "data" / "offer-library.json"


def load(library_path: Path) -> int:
    """Upsert all offers from the JSON file into sdr_knowledge. Returns row count."""
    from src.config import load_config
    from src.memory.db import get_connection, init_pool

    load_dotenv()
    cfg = load_config()
    init_pool(cfg.postgres_dsn)

    with library_path.open(encoding="utf-8") as fh:
        payload = json.load(fh)

    offers: list[dict] = payload.get("offers", [])
    if not offers:
        print("offer-library.json contains no offers — nothing to load.")
        return 0

    upserted = 0
    with get_connection() as conn:
        with conn.cursor() as cur:
            for offer in offers:
                name = offer.get("name", "").strip()
                description = offer.get("description", "")
                keywords = offer.get("keywords", [])

                if not name:
                    print(f"Skipping unnamed offer: {offer}", file=sys.stderr)
                    continue

                cur.execute(
                    """
                    INSERT INTO sdr_knowledge (category, name, description, keywords, updated_at)
                    VALUES ('offer', %s, %s, %s, now())
                    ON CONFLICT (category, name)
                    DO UPDATE SET
                        description = EXCLUDED.description,
                        keywords    = EXCLUDED.keywords,
                        updated_at  = now()
                    """,
                    (name, description, keywords),
                )
                upserted += 1

    print(f"Loaded {upserted} offer(s) from {library_path} into sdr_knowledge.")
    return upserted


def main() -> None:
    parser = argparse.ArgumentParser(description="Load TechNova offer library into sdr_knowledge table.")
    parser.add_argument(
        "--path",
        type=Path,
        default=_DEFAULT_PATH,
        help="Path to offer-library.json (default: backend/employees/sdr_002/data/offer-library.json)",
    )
    args = parser.parse_args()

    if not args.path.exists():
        print(f"Error: file not found: {args.path}", file=sys.stderr)
        sys.exit(1)

    count = load(args.path)
    sys.exit(0 if count >= 0 else 1)


if __name__ == "__main__":
    main()
