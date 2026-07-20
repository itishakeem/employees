"""Escalation record repository for BDS-001.

Stores all human escalation events across all 10 discovery stages.
All 8 reason codes from escalation-notification.json are enforced here.
"""
from __future__ import annotations

import json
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
        "discovery",
        "qualification",
        "research",
        "decision_makers",
        "analysis",
        "bottlenecks",
        "opportunities",
        "roi",
        "reporting",
    }
)

VALID_REQUIRED_ACTIONS = frozenset({"confirm", "override", "provide_information", "close"})


class EscalationRepository:

    def create(
        self,
        assignment_id: str,
        company_name: str,
        stage_at_escalation: str,
        reason_code: str,
        evidence_summary: str,
        required_action: str,
        reason_description: str | None = None,
        confidence_score: float | None = None,
        required_information: str | None = None,
        resume_webhook_url: str | None = None,
    ) -> dict:
        """Insert an EscalationRecord.

        Raises ValueError for invalid reason_code, stage, or required_action.
        """
        if reason_code not in VALID_REASON_CODES:
            raise ValueError(
                f"Invalid reason_code '{reason_code}'. Must be one of: {sorted(VALID_REASON_CODES)}"
            )
        if stage_at_escalation not in VALID_STAGES:
            raise ValueError(
                f"Invalid stage_at_escalation '{stage_at_escalation}'. Must be one of: {sorted(VALID_STAGES)}"
            )
        if required_action not in VALID_REQUIRED_ACTIONS:
            raise ValueError(
                f"Invalid required_action '{required_action}'. Must be one of: {sorted(VALID_REQUIRED_ACTIONS)}"
            )

        record_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)

        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO escalations (
                        id, assignment_id, company_name,
                        stage_at_escalation, reason_code, reason_description,
                        evidence_summary, confidence_score, required_action,
                        required_information, resume_webhook_url,
                        resolved, notified_at, created_at
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s,
                        FALSE, %s, %s
                    )
                    RETURNING *;
                    """,
                    (
                        record_id,
                        assignment_id,
                        company_name,
                        stage_at_escalation,
                        reason_code,
                        reason_description,
                        evidence_summary,
                        confidence_score,
                        required_action,
                        required_information,
                        resume_webhook_url,
                        now,
                        now,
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
                    "SELECT * FROM escalations WHERE assignment_id = %s ORDER BY created_at DESC;",
                    (assignment_id,),
                )
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, row)) for row in cur.fetchall()]

    def get_by_id(self, record_id: str) -> dict:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM escalations WHERE id = %s;", (record_id,))
                row = cur.fetchone()
                if not row:
                    raise ValueError(f"Escalation {record_id} not found")
                cols = [d[0] for d in cur.description]
                return dict(zip(cols, row))

    def mark_resolved(
        self,
        record_id: str,
        resolution: str,
        human_action: str,
    ) -> dict:
        """Mark an escalation as resolved with the human's response.

        Args:
            record_id: Escalation UUID.
            resolution: Free-text description of how the escalation was resolved.
            human_action: The required_action value the human selected.

        Returns:
            Updated EscalationRecord dict.
        """
        if human_action not in VALID_REQUIRED_ACTIONS:
            raise ValueError(f"Invalid human_action '{human_action}'")

        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE escalations
                    SET resolved = TRUE,
                        resolution_notes = %s,
                        human_action = %s,
                        resolved_at = %s
                    WHERE id = %s
                    RETURNING *;
                    """,
                    (resolution, human_action, datetime.now(timezone.utc), record_id),
                )
                row = cur.fetchone()
                if not row:
                    raise ValueError(f"Escalation {record_id} not found")
                cols = [d[0] for d in cur.description]
                return dict(zip(cols, row))
