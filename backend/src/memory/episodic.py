"""Episodic memory layer for BDS-001 — backed by PostgreSQL.

Stores completed discovery records and the company registry used for
duplicate detection across sessions. Domain lookup queries qualified_companies
directly; fuzzy name matching is performed in-process using rapidfuzz.

Previously backed by n8n Data Store — migrated to PostgreSQL when n8n was
removed from the active runtime (ADR-004).
"""
from __future__ import annotations

import json
from typing import Any

from rapidfuzz import fuzz

from src.memory import MemoryLayer
from src.memory.db import get_connection
from src.utils.logging import get_logger

log = get_logger(__name__)


class EpisodicMemory(MemoryLayer):
    """Duplicate-detection and cross-session discovery registry.

    Uses the qualified_companies table as the canonical source of truth for
    previously researched companies. Any company that has ever been qualified
    is treated as a potential duplicate regardless of which assignment found it.
    """

    # ------------------------------------------------------------------
    # MemoryLayer interface (generic key/value via longterm_kv)
    # ------------------------------------------------------------------

    def read(self, key: str) -> Any | None:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT value FROM longterm_kv WHERE key = %s;", (key,))
                row = cur.fetchone()
        return row[0] if row else None

    def write(self, key: str, value: Any) -> None:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO longterm_kv (key, value, updated_at)
                    VALUES (%s, %s::jsonb, NOW())
                    ON CONFLICT (key) DO UPDATE
                        SET value = EXCLUDED.value, updated_at = NOW();
                    """,
                    (key, json.dumps(value)),
                )

    def delete(self, key: str) -> None:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM longterm_kv WHERE key = %s;", (key,))

    # ------------------------------------------------------------------
    # Discovery-specific operations (duplicate detection)
    # ------------------------------------------------------------------

    def store_discovery(self, company_domain: str, record: dict) -> None:
        """No-op: qualified_companies IS the authoritative discovery store."""
        pass

    def get_by_domain(self, domain: str) -> dict | None:
        """Exact domain match against qualified_companies."""
        if not domain:
            return None
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, company_name, company_domain, industry
                    FROM qualified_companies
                    WHERE company_domain = %s
                    LIMIT 1;
                    """,
                    (domain,),
                )
                row = cur.fetchone()
                if not row:
                    return None
                cols = [d[0] for d in cur.description]
                record = dict(zip(cols, row))
                record["id"] = str(record["id"])
                return record

    def get_by_name_fuzzy(
        self,
        company_name: str,
        industry: str | None = None,
        threshold: float = 0.85,
    ) -> list[dict]:
        """Fuzzy name match using token sort ratio against qualified_companies."""
        with get_connection() as conn:
            with conn.cursor() as cur:
                if industry:
                    cur.execute(
                        """
                        SELECT id, company_name, company_domain, industry
                        FROM qualified_companies
                        WHERE LOWER(industry) = LOWER(%s);
                        """,
                        (industry,),
                    )
                else:
                    cur.execute(
                        "SELECT id, company_name, company_domain, industry "
                        "FROM qualified_companies;"
                    )
                cols = [d[0] for d in cur.description]
                rows = cur.fetchall()

        normalised_query = _normalise_name(company_name)
        matches: list[dict] = []

        for row in rows:
            record = dict(zip(cols, row))
            stored_name = record.get("company_name", "")
            score = fuzz.token_sort_ratio(
                normalised_query, _normalise_name(stored_name)
            ) / 100.0
            if score >= threshold:
                record["id"] = str(record["id"])
                record["_match_score"] = score
                matches.append(record)

        return sorted(matches, key=lambda x: x["_match_score"], reverse=True)

    def list_all(self) -> list[dict]:
        """Return all qualified companies (for weekly summary reporting)."""
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id, company_name, company_domain, industry "
                    "FROM qualified_companies;"
                )
                cols = [d[0] for d in cur.description]
                return [
                    {**dict(zip(cols, row)), "id": str(row[0])}
                    for row in cur.fetchall()
                ]


def _normalise_name(name: str) -> str:
    """Strip common legal suffixes and lowercase for fuzzy comparison."""
    suffixes = [
        " ltd", " limited", " llc", " inc", " incorporated",
        " corp", " corporation", " pty", " pty ltd", " plc",
        " gmbh", " ag", " bv",
    ]
    lower = name.lower().strip()
    for suffix in suffixes:
        if lower.endswith(suffix):
            lower = lower[: -len(suffix)].strip()
    return lower
