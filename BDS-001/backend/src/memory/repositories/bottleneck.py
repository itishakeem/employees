"""Bottleneck repository for BDS-001.

Enforces: every bottleneck must have len(evidence) ≥ 1 before INSERT.
Evidence is a list of SourceCitation dicts stored as JSONB.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from src.memory.db import get_connection
from src.utils.logging import get_logger

log = get_logger(__name__)

_VALID_CATEGORIES = {
    "manual_data_entry", "repetitive_admin", "communication_delay",
    "slow_approval", "data_duplication", "customer_response",
    "sales_inefficiency", "other",
}
_CATEGORY_MAP = {
    "data_entry": "manual_data_entry", "scheduling": "repetitive_admin",
    "communication": "communication_delay", "reporting": "manual_data_entry",
    "document_management": "manual_data_entry", "customer_service": "customer_response",
    "compliance": "manual_data_entry",
}
_VALID_SEVERITIES = {"high", "medium", "low"}


def _norm_category(raw: str) -> str:
    s = (raw or "").lower().strip()
    if s in _VALID_CATEGORIES:
        return s
    return _CATEGORY_MAP.get(s, "other")


def _norm_severity(raw: str) -> str:
    s = (raw or "").lower().strip()
    return s if s in _VALID_SEVERITIES else "medium"


class BottleneckRepository:

    def create(
        self,
        qualified_company_id: str,
        assignment_id: str,
        description: str,
        bottleneck_category: str,
        business_impact: str,
        evidence: list[dict],
        severity: str = "medium",
        confidence_score: float = 0.0,
    ) -> dict:
        """Insert a Bottleneck record.

        Raises ValueError if evidence list is empty — every bottleneck
        must be backed by at least one source from the BusinessProfile.
        """
        if not evidence:
            raise ValueError(
                f"Bottleneck '{description[:60]}' requires at least one evidence source"
            )

        bottleneck_category = _norm_category(bottleneck_category)
        severity = _norm_severity(severity)

        record_id = str(uuid.uuid4())
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO bottlenecks (
                        id, qualified_company_id, assignment_id,
                        description, bottleneck_category, business_impact,
                        evidence, severity, confidence_score, identified_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s)
                    RETURNING *;
                    """,
                    (
                        record_id,
                        qualified_company_id,
                        assignment_id,
                        description,
                        bottleneck_category,
                        business_impact,
                        json.dumps(evidence),
                        severity,
                        confidence_score,
                        datetime.now(timezone.utc),
                    ),
                )
                row = cur.fetchone()
                cols = [d[0] for d in cur.description]
                record = dict(zip(cols, row))

        log.info(
            "Bottleneck created",
            extra={
                "assignment_id": assignment_id,
                "severity": severity,
                "evidence_count": len(evidence),
            },
        )
        return record

    def get_by_qualified_company(self, qualified_company_id: str) -> list[dict]:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM bottlenecks WHERE qualified_company_id = %s ORDER BY severity DESC, confidence_score DESC;",
                    (qualified_company_id,),
                )
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, row)) for row in cur.fetchall()]

    def get_by_assignment(self, assignment_id: str) -> list[dict]:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM bottlenecks WHERE assignment_id = %s ORDER BY severity DESC;",
                    (assignment_id,),
                )
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, row)) for row in cur.fetchall()]

    def get_by_id(self, record_id: str) -> dict:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM bottlenecks WHERE id = %s;", (record_id,))
                row = cur.fetchone()
                if not row:
                    raise ValueError(f"Bottleneck {record_id} not found")
                cols = [d[0] for d in cur.description]
                return dict(zip(cols, row))

