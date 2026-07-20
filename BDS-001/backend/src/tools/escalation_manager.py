"""Escalation manager for BDS-001.

Central orchestrator for:
  - Determining whether to escalate (should_escalate)
  - Creating EscalationRecords and emitting the notification payload (trigger_escalation)
  - Processing human responses and producing ResumptionInstructions (process_response)
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from src.memory.repositories.escalation import EscalationRepository, VALID_REQUIRED_ACTIONS
from src.reports.escalation_formatter import format_escalation_notification
from src.utils.logging import get_logger

log = get_logger(__name__)

# Reason codes that always trigger escalation regardless of confidence score
_ALWAYS_ESCALATE_CODES = frozenset(
    {
        "conflicting_evidence",
        "legal_compliance_uncertainty",
        "high_value_enterprise_opportunity",
        "strategy_requires_human_judgment",
        "no_public_information_available",
        "information_unverifiable",
    }
)


@dataclass
class ResumptionInstruction:
    """Instruction produced after a human responds to an escalation."""

    escalation_id: str
    assignment_id: str
    action: str
    resolution: str
    should_resume: bool
    override_data: Optional[dict] = None


def should_escalate(
    confidence_score: float,
    reason_code: str,
    confidence_threshold: float = 0.60,
) -> bool:
    """Determine whether to trigger a human escalation.

    Args:
        confidence_score: Current stage confidence (0.0–1.0).
        reason_code: The specific escalation trigger code from the contract.
        confidence_threshold: Configured minimum acceptable confidence (default 0.60).

    Returns:
        True if escalation should be triggered.
    """
    if reason_code in _ALWAYS_ESCALATE_CODES:
        return True
    if confidence_score < confidence_threshold:
        return True
    return False


def trigger_escalation(
    assignment_id: str,
    company_name: str,
    stage: str,
    reason_code: str,
    evidence_summary: str,
    required_action: str = "provide_information",
    reason_description: str | None = None,
    confidence_score: float | None = None,
    required_information: str | None = None,
    n8n_base_url: str = "",
    escalation_repo: EscalationRepository | None = None,
) -> dict:
    """Create an EscalationRecord and emit a validated escalation-notification payload.

    Args:
        assignment_id: Active research assignment UUID.
        company_name: Company being researched at the time of escalation.
        stage: Stage name from VALID_STAGES (e.g. 'research', 'bottlenecks').
        reason_code: One of the 8 reason codes from the contract.
        evidence_summary: What BDS-001 found and what is missing or conflicting.
        required_action: What the human must do — confirm/override/provide_information/close.
        reason_description: Human-readable explanation of the escalation.
        confidence_score: Score at time of escalation (for confidence_below_threshold).
        required_information: Specific information needed when required_action=provide_information.
        n8n_base_url: Base URL for the resume webhook.
        escalation_repo: Optional injected repo (defaults to new EscalationRepository()).

    Returns:
        Dict with:
            - escalation_record: persisted EscalationRecord
            - notification_payload: validated escalation-notification.json dict
    """
    repo = escalation_repo or EscalationRepository()

    record = repo.create(
        assignment_id=assignment_id,
        company_name=company_name,
        stage_at_escalation=stage,
        reason_code=reason_code,
        evidence_summary=evidence_summary,
        required_action=required_action,
        reason_description=reason_description,
        confidence_score=confidence_score,
        required_information=required_information,
    )

    notification = format_escalation_notification(record, n8n_base_url=n8n_base_url)

    log.info(
        "Escalation triggered",
        extra={
            "assignment_id": assignment_id,
            "escalation_id": record["id"],
            "reason_code": reason_code,
            "stage": stage,
        },
    )

    return {
        "escalation_record": record,
        "notification_payload": notification,
    }


def process_response(
    escalation_id: str,
    action: str,
    resolution: str,
    override_data: dict | None = None,
    escalation_repo: EscalationRepository | None = None,
) -> ResumptionInstruction:
    """Handle a human response to an escalation and produce a ResumptionInstruction.

    Args:
        escalation_id: UUID of the escalation being responded to.
        action: Human's chosen action — must be one of confirm/override/provide_information/close.
        resolution: Free-text description of how the human resolved the escalation.
        override_data: Optional structured data the human is providing (for provide_information/override).
        escalation_repo: Optional injected repo.

    Returns:
        ResumptionInstruction indicating whether and how the workflow should resume.

    Raises:
        ValueError: If action is not a valid required_action enum value.
    """
    if action not in VALID_REQUIRED_ACTIONS:
        raise ValueError(
            f"Invalid action '{action}'. Must be one of: {sorted(VALID_REQUIRED_ACTIONS)}"
        )

    repo = escalation_repo or EscalationRepository()
    record = repo.mark_resolved(
        record_id=escalation_id,
        resolution=resolution,
        human_action=action,
    )

    should_resume = action != "close"

    instruction = ResumptionInstruction(
        escalation_id=escalation_id,
        assignment_id=record["assignment_id"],
        action=action,
        resolution=resolution,
        should_resume=should_resume,
        override_data=override_data,
    )

    log.info(
        "Escalation response processed",
        extra={
            "escalation_id": escalation_id,
            "action": action,
            "should_resume": should_resume,
        },
    )

    return instruction
