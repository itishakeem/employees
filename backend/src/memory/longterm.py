"""Long-term memory layer for BDS-001 — backed by PostgreSQL.

Stores organisational knowledge that persists across sessions and is
updated on a weekly/controlled schedule:
  - Digital Employee Library
  - ICP definitions
  - Industry knowledge patterns
"""
from __future__ import annotations

import json
from typing import Any

from src.memory import MemoryLayer
from src.memory.db import get_connection


class LongTermMemory(MemoryLayer):
    """Generic key/value passthrough — thin wrapper over get_connection()."""

    def read(self, key: str) -> Any | None:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT value FROM longterm_kv WHERE key = %s;", (key,)
                )
                row = cur.fetchone()
                return json.loads(row[0]) if row else None

    def write(self, key: str, value: Any) -> None:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO longterm_kv (key, value)
                    VALUES (%s, %s)
                    ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = NOW();
                    """,
                    (key, json.dumps(value)),
                )

    def delete(self, key: str) -> None:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM longterm_kv WHERE key = %s;", (key,))

    # ------------------------------------------------------------------
    # Digital Employee Library
    # ------------------------------------------------------------------

    def get_all_digital_employees(self) -> list[dict]:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id, name, description, business_problems_solved, "
                    "suited_industries, capabilities, evidence_required, expected_roi_category "
                    "FROM digital_employee_library ORDER BY name;"
                )
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, row)) for row in cur.fetchall()]

    def get_digital_employee_by_capability(
        self, bottleneck_category: str, industry: str | None = None
    ) -> list[dict]:
        """Return Digital Employees ranked by capability match and ROI category.

        Matches against the capabilities and suited_industries arrays.
        Returns empty list if no match found.
        """
        with get_connection() as conn:
            with conn.cursor() as cur:
                if industry:
                    cur.execute(
                        """
                        SELECT id, name, description, capabilities, expected_roi_category
                        FROM digital_employee_library
                        WHERE %s = ANY(capabilities)
                           OR %s = ANY(suited_industries)
                        ORDER BY
                            CASE expected_roi_category
                                WHEN 'high' THEN 1
                                WHEN 'medium' THEN 2
                                WHEN 'low' THEN 3
                                ELSE 4
                            END;
                        """,
                        (bottleneck_category, industry),
                    )
                else:
                    cur.execute(
                        """
                        SELECT id, name, description, capabilities, expected_roi_category
                        FROM digital_employee_library
                        WHERE %s = ANY(capabilities)
                        ORDER BY
                            CASE expected_roi_category
                                WHEN 'high' THEN 1
                                WHEN 'medium' THEN 2
                                WHEN 'low' THEN 3
                                ELSE 4
                            END;
                        """,
                        (bottleneck_category,),
                    )
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, row)) for row in cur.fetchall()]

    def upsert_digital_employee(self, de: dict) -> None:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO digital_employee_library
                        (id, name, description, business_problems_solved,
                         suited_industries, capabilities, evidence_required, expected_roi_category)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO UPDATE SET
                        name = EXCLUDED.name,
                        description = EXCLUDED.description,
                        business_problems_solved = EXCLUDED.business_problems_solved,
                        suited_industries = EXCLUDED.suited_industries,
                        capabilities = EXCLUDED.capabilities,
                        evidence_required = EXCLUDED.evidence_required,
                        expected_roi_category = EXCLUDED.expected_roi_category,
                        updated_at = NOW();
                    """,
                    (
                        de["id"], de["name"], de["description"],
                        de.get("business_problems_solved", []),
                        de.get("suited_industries", []),
                        de.get("capabilities", []),
                        de.get("evidence_required", []),
                        de.get("expected_roi_category", "variable"),
                    ),
                )

    # ------------------------------------------------------------------
    # ICP definitions
    # ------------------------------------------------------------------

    def get_active_icp(self, icp_id: str) -> dict | None:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM icp_definitions WHERE id = %s AND superseded_at IS NULL;",
                    (icp_id,),
                )
                row = cur.fetchone()
                if not row:
                    return None
                cols = [d[0] for d in cur.description]
                return dict(zip(cols, row))

    # ------------------------------------------------------------------
    # Industry knowledge
    # ------------------------------------------------------------------

    def get_industry_knowledge(self, industry_name: str) -> dict | None:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM industry_knowledge WHERE LOWER(industry_name) = LOWER(%s);",
                    (industry_name,),
                )
                row = cur.fetchone()
                if not row:
                    return None
                cols = [d[0] for d in cur.description]
                return dict(zip(cols, row))
