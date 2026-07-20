"""BusinessProfile repository for BDS-001.

Stores the structured research output for a qualified company
including JSONB sources[] as List[SourceCitation].
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from src.memory.db import get_connection
from src.utils.logging import get_logger

log = get_logger(__name__)


class BusinessProfileRepository:

    def create(
        self,
        qualified_company_id: str,
        assignment_id: str,
        products_services: list[str],
        revenue_model: str,
        customer_segments: list[str],
        company_size_estimate: str,
        growth_stage: str,
        sources: list[dict],
        confidence_score: float,
        information_age_flag: bool = False,
        workflow_summary: str | None = None,
        customer_journey_summary: str | None = None,
        communication_methods: list[str] | None = None,
        administrative_processes: list[str] | None = None,
    ) -> dict:
        """Insert a new BusinessProfile record.

        sources is a list of SourceCitation dicts — stored as JSONB.
        Raises ValueError if sources list is empty (constitution: every claim needs a citation).
        """
        if not sources:
            raise ValueError("BusinessProfile requires at least one source citation")

        record_id = str(uuid.uuid4())
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO business_profiles (
                        id, qualified_company_id, assignment_id,
                        products_services, revenue_model, customer_segments,
                        company_size_estimate, growth_stage,
                        sources, confidence_score, information_age_flag,
                        workflow_summary, customer_journey_summary,
                        communication_methods, administrative_processes,
                        created_at
                    ) VALUES (
                        %s, %s, %s,
                        %s, %s, %s,
                        %s, %s,
                        %s::jsonb, %s, %s,
                        %s, %s,
                        %s, %s,
                        %s
                    ) RETURNING *;
                    """,
                    (
                        record_id,
                        qualified_company_id,
                        assignment_id,
                        json.dumps(products_services),
                        revenue_model,
                        json.dumps(customer_segments),
                        company_size_estimate,
                        growth_stage,
                        json.dumps(sources),
                        confidence_score,
                        information_age_flag,
                        workflow_summary,
                        customer_journey_summary,
                        json.dumps(communication_methods or []),
                        json.dumps(administrative_processes or []),
                        datetime.now(timezone.utc),
                    ),
                )
                row = cur.fetchone()
                cols = [d[0] for d in cur.description]
                record = dict(zip(cols, row))

        log.info(
            "BusinessProfile created",
            extra={
                "qualified_company_id": qualified_company_id,
                "confidence_score": confidence_score,
                "source_count": len(sources),
                "information_age_flag": information_age_flag,
            },
        )
        return record

    def get_by_qualified_company(self, qualified_company_id: str) -> dict | None:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM business_profiles WHERE qualified_company_id = %s ORDER BY created_at DESC LIMIT 1;",
                    (qualified_company_id,),
                )
                row = cur.fetchone()
                if not row:
                    return None
                cols = [d[0] for d in cur.description]
                return dict(zip(cols, row))

    def get_by_id(self, record_id: str) -> dict:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM business_profiles WHERE id = %s;", (record_id,))
                row = cur.fetchone()
                if not row:
                    raise ValueError(f"BusinessProfile {record_id} not found")
                cols = [d[0] for d in cur.description]
                return dict(zip(cols, row))

    def update(self, record_id: str, **fields) -> dict:
        """Partial update — only provided fields are changed."""
        allowed = {
            "products_services", "revenue_model", "customer_segments",
            "company_size_estimate", "growth_stage", "sources",
            "confidence_score", "information_age_flag",
            "workflow_summary", "customer_journey_summary",
            "communication_methods", "administrative_processes",
        }
        jsonb_fields = {"products_services", "customer_segments", "sources",
                        "communication_methods", "administrative_processes"}
        updates = {k: v for k, v in fields.items() if k in allowed}
        if not updates:
            raise ValueError("No valid fields provided for update")

        set_clauses = []
        values = []
        for col, val in updates.items():
            if col in jsonb_fields:
                set_clauses.append(f"{col} = %s::jsonb")
                values.append(json.dumps(val))
            else:
                set_clauses.append(f"{col} = %s")
                values.append(val)

        values.append(record_id)
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"UPDATE business_profiles SET {', '.join(set_clauses)} WHERE id = %s RETURNING *;",
                    values,
                )
                row = cur.fetchone()
                if not row:
                    raise ValueError(f"BusinessProfile {record_id} not found")
                cols = [d[0] for d in cur.description]
                return dict(zip(cols, row))
