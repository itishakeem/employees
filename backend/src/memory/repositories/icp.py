"""ICPDefinition repository for BDS-001.

Manages versioned ICP definitions. When an ICP is updated, the existing
record is marked superseded and a new record is created with version + 1.
"""
from __future__ import annotations

import decimal
import uuid
from datetime import date

from src.memory.db import get_connection


def _normalize(record: dict) -> dict:
    """Convert all psycopg2 types to JSON-serializable Python primitives."""
    out = {}
    for k, v in record.items():
        if v is None:
            out[k] = v
        elif hasattr(v, "isoformat"):        # datetime, date
            out[k] = v.isoformat()
        elif hasattr(v, "hex"):              # UUID
            out[k] = str(v)
        elif isinstance(v, decimal.Decimal):
            out[k] = float(v)
        else:
            out[k] = v
    return out


class ICPNotFoundError(Exception):
    pass


class ICPRepository:
    def create(
        self,
        name: str,
        target_industries: list[str],
        target_regions: list[str],
        created_by: str,
        size_range_min: int | None = None,
        size_range_max: int | None = None,
        business_model_types: list[str] | None = None,
        exclusion_rules: list[str] | None = None,
        custom_rules: list[str] | None = None,
    ) -> dict:
        """Create a new ICP definition at version 1."""
        icp_id = str(uuid.uuid4())
        today = date.today().isoformat()
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO icp_definitions
                        (id, version, name, target_industries, target_regions,
                         size_range_min, size_range_max, business_model_types,
                         exclusion_rules, custom_rules, created_by, effective_from)
                    VALUES (%s, 1, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING *;
                    """,
                    (
                        icp_id, name,
                        target_industries, target_regions,
                        size_range_min, size_range_max,
                        business_model_types or [],
                        exclusion_rules or [],
                        custom_rules or [],
                        created_by, today,
                    ),
                )
                row = cur.fetchone()
                cols = [d[0] for d in cur.description]
                return dict(zip(cols, row))

    def get_by_id(self, icp_id: str) -> dict:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM icp_definitions WHERE id = %s;", (icp_id,))
                row = cur.fetchone()
                if not row:
                    raise ICPNotFoundError(icp_id)
                return _normalize(dict(zip([d[0] for d in cur.description], row)))

    def get_active(self, icp_id: str) -> dict:
        """Return the ICP only if it is currently active (superseded_at IS NULL)."""
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM icp_definitions WHERE id = %s AND superseded_at IS NULL;",
                    (icp_id,),
                )
                row = cur.fetchone()
                if not row:
                    raise ICPNotFoundError(
                        f"ICP '{icp_id}' not found or has been superseded."
                    )
                return _normalize(dict(zip([d[0] for d in cur.description], row)))

    def list_active(self, created_by: str | None = None) -> list[dict]:
        """Return all currently active ICP definitions."""
        with get_connection() as conn:
            with conn.cursor() as cur:
                if created_by:
                    cur.execute(
                        "SELECT * FROM icp_definitions WHERE superseded_at IS NULL "
                        "AND created_by = %s ORDER BY effective_from DESC;",
                        (created_by,),
                    )
                else:
                    cur.execute(
                        "SELECT * FROM icp_definitions WHERE superseded_at IS NULL "
                        "ORDER BY effective_from DESC;"
                    )
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, row)) for row in cur.fetchall()]

    def version_update(
        self,
        existing_icp_id: str,
        name: str | None = None,
        target_industries: list[str] | None = None,
        target_regions: list[str] | None = None,
        size_range_min: int | None = None,
        size_range_max: int | None = None,
        business_model_types: list[str] | None = None,
        exclusion_rules: list[str] | None = None,
        custom_rules: list[str] | None = None,
    ) -> dict:
        """Create a new version of an ICP and supersede the old one.

        Returns the new ICP record.
        """
        existing = self.get_active(existing_icp_id)
        today = date.today().isoformat()
        new_id = str(uuid.uuid4())

        with get_connection() as conn:
            with conn.cursor() as cur:
                # Supersede old record
                cur.execute(
                    "UPDATE icp_definitions SET superseded_at = %s WHERE id = %s;",
                    (today, existing_icp_id),
                )
                # Create new record with incremented version
                cur.execute(
                    """
                    INSERT INTO icp_definitions
                        (id, version, name, target_industries, target_regions,
                         size_range_min, size_range_max, business_model_types,
                         exclusion_rules, custom_rules, created_by, effective_from)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING *;
                    """,
                    (
                        new_id,
                        existing["version"] + 1,
                        name or existing["name"],
                        target_industries or existing["target_industries"],
                        target_regions or existing["target_regions"],
                        size_range_min if size_range_min is not None else existing["size_range_min"],
                        size_range_max if size_range_max is not None else existing["size_range_max"],
                        business_model_types or existing["business_model_types"],
                        exclusion_rules or existing["exclusion_rules"],
                        custom_rules or existing["custom_rules"],
                        existing["created_by"],
                        today,
                    ),
                )
                row = cur.fetchone()
                cols = [d[0] for d in cur.description]
                return dict(zip(cols, row))
