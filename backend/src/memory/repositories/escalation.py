"""Escalation record repository for BDS-001.

Aligned to the actual escalation_records table schema:
  id, assignment_id, stage_at_escalation, reason_code, evidence_summary,
  required_action, confidence_score, notified_at, resolved_at, resolution, resolved_by

Columns that appeared in the original code but are absent from the table
(company_name, reason_description, required_information, resume_webhook_url,
resolved bool) have been removed.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from src.memory.db import get_connection
from src.utils.logging import get_logger

log = get_logger(__name__)

VALID_REASON_CODES = frozenset(
    {
        "conflicting_evidence",
        "decision_maker_not_found",
        "high_value_enterprise_opportunity",
        "legal_compliance_uncertainty",
        "confidence_below_threshold",
        "information_unverifiable",
        "strategy_requires_human_judgment",
        "no_public_information_available",
    }
)

VALID_STAGES = frozenset(
    {
        "discovery", "qualification", "research", "decision_makers",
        "analysis", "bottlenecks", "opportunities", "roi", "reporting",
    }
)

VALID_REQUIRED_ACTIONS = frozenset({"confirm", "override", "provide_information", "close"})


class EscalationRepository:

    def create(
        self,
        assignment_id: str,
        stage_at_escalation: str,
        reason_code: str,
        evidence_summary: str,
        required_action: str = "confirm",
        confidence_score: float | None = None,
        # legacy kwargs accepted but ignored (columns don't exist in schema)
        company_name: str | None = None,
        reason_description: str | None = None,
        required_information: str | None = None,
        resume_webhook_url: str | None = None,
    ) -> dict:
        """Insert an EscalationRecord. Returns the created record dict."""
        if reason_code not in VALID_REASON_CODES:
            raise ValueError(
                f"Invalid reason_code '{reason_code}'. "
                f"Must be one of: {sorted(VALID_REASON_CODES)}"
            )
        if stage_at_escalation not in VALID_STAGES:
            raise ValueError(
                f"Invalid stage_at_escalation '{stage_at_escalation}'. "
                f"Must be one of: {sorted(VALID_STAGES)}"
            )
        if required_action not in VALID_REQUIRED_ACTIONS:
            raise ValueError(
                f"Invalid required_action '{required_action}'. "
                f"Must be one of: {sorted(VALID_REQUIRED_ACTIONS)}"
            )

        record_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)

        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO escalation_records (
                        id, assignment_id, stage_at_escalation,
                        reason_code, evidence_summary, required_action,
                        confidence_score, notified_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING *;
                    """,
                    (
                        record_id, assignment_id, stage_at_escalation,
                        reason_code, evidence_summary, required_action,
                        confidence_score, now,
                    ),
                )
                row = cur.fetchone()
                cols = [d[0] for d in cur.description]
                record = dict(zip(cols, row))

        log.info(
            "Escalation created",
            extra={
                "assignment_id": assignment_id,
                "reason_code": reason_code,
                "stage": stage_at_escalation,
            },
        )
        return record

    def get_by_assignment(self, assignment_id: str) -> list[dict]:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM escalation_records "
                    "WHERE assignment_id = %s ORDER BY notified_at DESC;",
                    (assignment_id,),
                )
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, row)) for row in cur.fetchall()]

    def get_by_id(self, record_id: str) -> dict:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM escalation_records WHERE id = %s;",
                    (record_id,),
                )
                row = cur.fetchone()
                if not row:
                    raise ValueError(f"Escalation {record_id} not found")
                cols = [d[0] for d in cur.description]
                return dict(zip(cols, row))

    def mark_resolved(
        self,
        record_id: str,
        resolution: str,
        resolved_by: str = "operator",
    ) -> dict:
        """Mark an escalation as resolved."""
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE escalation_records
                    SET resolved_at  = %s,
                        resolution   = %s,
                        resolved_by  = %s
                    WHERE id = %s
                    RETURNING *;
                    """,
                    (datetime.now(timezone.utc), resolution, resolved_by, record_id),
                )
                row = cur.fetchone()
                if not row:
                    raise ValueError(f"Escalation {record_id} not found")
                cols = [d[0] for d in cur.description]
                return dict(zip(cols, row))
