"""Escalation notification formatter for BDS-001.

Builds the escalation-notification.json contract output from an EscalationRecord
and validates it against the loaded JSON Schema before returning.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import jsonschema

from src.utils.logging import get_logger

log = get_logger(__name__)

_SCHEMA_PATH = Path(__file__).parent.parent / "schemas" / "escalation-notification.schema.json"


def _load_schema() -> dict:
    return json.loads(_SCHEMA_PATH.read_text(encoding="utf-8"))


def format_escalation_notification(
    escalation_record: dict,
    n8n_base_url: str = "",
) -> dict:
    """Build and validate an escalation-notification payload.

    Args:
        escalation_record: Dict from EscalationRepository.create().
        n8n_base_url: Optional base URL for the resume webhook (e.g. https://n8n.technova.internal).

    Returns:
        Validated escalation-notification dict ready for JSON serialisation and delivery.

    Raises:
        jsonschema.ValidationError: If the assembled payload does not conform to the contract.
    """
    escalation_id = escalation_record["id"]

    resume_url = escalation_record.get("resume_webhook_url") or (
        f"{n8n_base_url}/webhook/escalation-response/{escalation_id}"
        if n8n_base_url
        else None
    )

    notified_at = escalation_record.get("notified_at")
    if isinstance(notified_at, datetime):
        notified_at = notified_at.isoformat()
    elif notified_at is None:
        notified_at = datetime.now(timezone.utc).isoformat()

    payload: dict = {
        "escalation_id": escalation_id,
        "assignment_id": escalation_record["assignment_id"],
        "company_name": escalation_record["company_name"],
        "stage_at_escalation": escalation_record["stage_at_escalation"],
        "reason_code": escalation_record["reason_code"],
        "evidence_summary": escalation_record["evidence_summary"],
        "required_action": escalation_record["required_action"],
        "notified_at": notified_at,
    }

    # Optional fields — only include when present
    if escalation_record.get("reason_description"):
        payload["reason_description"] = escalation_record["reason_description"]
    if escalation_record.get("confidence_score") is not None:
        payload["confidence_score"] = float(escalation_record["confidence_score"])
    if escalation_record.get("required_information"):
        payload["required_information"] = escalation_record["required_information"]
    if resume_url:
        payload["resume_webhook_url"] = resume_url

    schema = _load_schema()
    try:
        jsonschema.validate(instance=payload, schema=schema)
    except jsonschema.ValidationError as exc:
        log.error(
            "Escalation notification failed schema validation",
            extra={
                "escalation_id": escalation_id,
                "validation_error": str(exc.message),
            },
        )
        raise

    return payload
