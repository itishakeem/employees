"""Stage 7 — Call Preparation Notes Generation.

Invokes Claude with the call-notes.md prompt and persists
the OutreachMessage (type: call_notes) to the database.
"""
from __future__ import annotations

import json
import uuid
from pathlib import Path

from src.config import Config
from src.memory.db import get_connection
from src.utils.logging import get_logger
from employees.sdr_002.models.message import MessageChannel, MessageType, OutreachMessage
from employees.sdr_002.models.personalization import PersonalizationContext
from employees.sdr_002.tools.claude_client import SDRClaudeClient, extract_json
from employees.sdr_002.validation import structural as structural_validator

log = get_logger(__name__)

_PROMPT = Path(__file__).parent.parent / "prompts" / "call-notes.md"


def _build_user_message(ctx: PersonalizationContext) -> str:
    secondary = (
        ", ".join(ctx.secondary_bottlenecks) if ctx.secondary_bottlenecks else "None identified"
    )
    return f"""Generate call preparation notes for an Account Executive using this BDR data:

Company Name: {ctx.company_name}
Industry: {ctx.industry}
Company Size Estimate: {ctx.company_size_estimate or "Not specified"}
Decision Maker Name: {ctx.decision_maker_name or "Not specified"}
Decision Maker Role: {ctx.decision_maker_role}
Workflow Summary: {ctx.workflow_summary}
Primary Bottleneck: {ctx.primary_bottleneck}
Secondary Bottlenecks: {secondary}
Primary AI Opportunity: {ctx.primary_ai_opportunity}
Matched TechNova Offer: {ctx.matched_technova_offer}
ROI Estimate: {ctx.roi_estimate or "Not specified"}
Expected Business Outcome: {ctx.expected_business_outcome}"""


def generate_call_notes(
    campaign_id: uuid.UUID,
    ctx: PersonalizationContext,
    config: Config,
) -> OutreachMessage:
    """Generate, validate, and persist call preparation notes."""
    client = SDRClaudeClient(config)
    user_msg = _build_user_message(ctx)
    max_attempts = config.sdr_max_regeneration_attempts
    last_error: Exception | None = None

    for attempt in range(1, max_attempts + 2):
        try:
            raw = client.complete(user_message=user_msg, system_prompt_path=_PROMPT)
            content = extract_json(raw)
        except (json.JSONDecodeError, ValueError) as exc:
            last_error = exc
            log.warning("Stage 7: JSON parse failed", extra={"attempt": attempt, "error": str(exc)})
            if attempt > max_attempts:
                break
            user_msg += f"\n\n---\nPREVIOUS ATTEMPT: invalid JSON: {exc}. Retry.\n---"
            continue

        try:
            structural_validator.validate(MessageType.CALL_NOTES, content)
        except Exception as exc:
            last_error = exc
            log.warning("Stage 7: Validation failed", extra={"attempt": attempt, "error": str(exc)})
            if attempt > max_attempts:
                break
            user_msg += f"\n\n---\nPREVIOUS ATTEMPT FAILED: {exc}. Retry.\n---"
            continue

        rendered = _render_call_notes(content)
        msg_id = str(uuid.uuid4())

        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO outreach_messages
                        (id, campaign_id, message_type, channel, content, rendered_body,
                         generation_attempts)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        msg_id,
                        str(campaign_id),
                        MessageType.CALL_NOTES,
                        MessageChannel.CONTACT_FORM,
                        json.dumps(content),
                        rendered,
                        attempt,
                    ),
                )

        log.info("Stage 7: Call notes generated", extra={"campaign_id": str(campaign_id)})
        return OutreachMessage(
            id=uuid.UUID(msg_id),
            campaign_id=campaign_id,
            message_type=MessageType.CALL_NOTES,
            channel=MessageChannel.CONTACT_FORM,
            content=content,
            rendered_body=rendered,
            generation_attempts=attempt,
        )

    raise RuntimeError(
        f"Stage 7: Call notes generation failed after {max_attempts + 1} attempts. "
        f"Last error: {last_error}"
    )


def _render_call_notes(content: dict) -> str:
    parts = [
        f"Company Summary:\n{content.get('company_summary', '')}",
        "",
        "Key Bottlenecks:",
        *[f"  - {b}" for b in content.get("key_bottlenecks", [])],
        "",
        f"AI Opportunity:\n{content.get('ai_opportunity', '')}",
        "",
        "Recommended Talking Points:",
        *[f"  - {tp}" for tp in content.get("recommended_talking_points", [])],
        "",
        "Objection Preparation:",
        *[f"  - {obj}" for obj in content.get("objection_preparation", [])],
        "",
        f"ROI Context:\n{content.get('roi_context', '')}",
    ]
    return "\n".join(parts)
