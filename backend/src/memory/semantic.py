"""Semantic memory layer for BDS-001 — backed by PostgreSQL.

Stores general business and domain knowledge that is stable across
sessions and updated monthly or on new industry addition:
  - Business terminology definitions
  - Operational best practices by industry
  - Company-type patterns
"""
from __future__ import annotations

import json
from typing import Any

from src.memory import MemoryLayer
from src.memory.db import get_connection


class SemanticMemory(MemoryLayer):
    def read(self, key: str) -> Any | None:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT value FROM semantic_kv WHERE key = %s;", (key,)
                )
                row = cur.fetchone()
                return json.loads(row[0]) if row else None

    def write(self, key: str, value: Any) -> None:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO semantic_kv (key, value)
                    VALUES (%s, %s)
                    ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = NOW();
                    """,
                    (key, json.dumps(value)),
                )

    def delete(self, key: str) -> None:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM semantic_kv WHERE key = %s;", (key,))

    # ------------------------------------------------------------------
    # Industry context helpers
    # ------------------------------------------------------------------

    def get_industry_context(self, industry: str) -> dict:
        """Return combined context for an industry: roles, bottlenecks, tips.

        Falls back to an empty dict if the industry is not yet catalogued.
        """
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT common_roles, typical_bottlenecks, common_tech_stack,
                           regulatory_context, research_tips
                    FROM industry_knowledge
                    WHERE LOWER(industry_name) = LOWER(%s);
                    """,
                    (industry,),
                )
                row = cur.fetchone()
                if not row:
                    return {}
                keys = ["common_roles", "typical_bottlenecks", "common_tech_stack",
                        "regulatory_context", "research_tips"]
                return dict(zip(keys, row))

    def get_terminology(self, term: str) -> str | None:
        """Look up a business/industry term definition."""
        result = self.read(f"terminology:{term.lower()}")
        return result if isinstance(result, str) else None

    def store_terminology(self, term: str, definition: str) -> None:
        self.write(f"terminology:{term.lower()}", definition)
