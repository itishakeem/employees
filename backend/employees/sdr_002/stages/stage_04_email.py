"""Stage 4 — Cold Email Generation.

Invokes Claude with the email-cold.md prompt, validates output,
and persists the OutreachMessage to the database.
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
from employees.sdr_002.signature import SIGNATURE_BLOCK, strip_trailing_signoff
from employees.sdr_002.tools.claude_client import SDRClaudeClient, extract_json
from employees.sdr_002.validation import content as content_validator
from employees.sdr_002.validation import structural as structural_validator

log = get_logger(__name__)

_PROMPT = Path(__file__).parent.parent / "prompts" / "email-cold.md"


def _build_user_message(ctx: PersonalizationContext) -> str:
    return f"""Generate a personalized cold email using the following verified BDR data:

Company Name: {ctx.company_name}
Industry: {ctx.industry}
Decision Maker Role: {ctx.decision_maker_role}
Workflow Summary: {ctx.workflow_summary}
Primary Bottleneck: {ctx.primary_bottleneck}
Primary AI Opportunity: {ctx.primary_ai_opportunity}
Matched TechNova Offer: {ctx.matched_technova_offer}
ROI Estimate: {ctx.roi_estimate or "Not specified"}
Expected Business Outcome: {ctx.expected_business_outcome}
Tone: {ctx.tone}"""


def _persist_message(
    conn,
    campaign_id: uuid.UUID,
    content: dict,
    rendered_body: str,
    score: int,
    attempts: int,
) -> str:
    msg_id = str(uuid.uuid4())
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO outreach_messages
                (id, campaign_id, message_type, channel, content, rendered_body,
                 outreach_confidence_score, generation_attempts)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                msg_id,
                str(campaign_id),
                MessageType.COLD_EMAIL,
                MessageChannel.EMAIL,
                json.dumps(content),
                rendered_body,
                score,
                attempts,
            ),
        )
    return msg_id


def generate_cold_email(
    campaign_id: uuid.UUID,
    ctx: PersonalizationContext,
    config: Config,
) -> OutreachMessage:
    """Generate, validate, and persist the cold email. Returns the persisted message."""
    client = SDRClaudeClient(config)
    user_msg = _build_user_message(ctx)
    max_attempts = config.sdr_max_regeneration_attempts
    last_error: Exception | None = None

    for attempt in range(1, max_attempts + 2):  # +2 so first attempt is attempt 1
        try:
            raw = client.complete(user_message=user_msg, system_prompt_path=_PROMPT)
            content = extract_json(raw)
        except (json.JSONDecodeError, ValueError) as exc:
            last_error = exc
            log.warning("Stage 4: JSON parse failed", extra={"attempt": attempt, "error": str(exc)})
            if attempt > max_attempts:
                break
            user_msg = _inject_error_context(user_msg, f"Your previous response was not valid JSON: {exc}")
            continue

        try:
            structural_validator.validate(MessageType.COLD_EMAIL, content)
            content_validator.validate(MessageType.COLD_EMAIL, content)
        except Exception as exc:
            last_error = exc
            log.warning("Stage 4: Validation failed", extra={"attempt": attempt, "error": str(exc)})
            if attempt > max_attempts:
                break
            user_msg = _inject_error_context(user_msg, str(exc))
            continue

        # Valid — persist and return
        rendered = _render_cold_email(content)
        with get_connection() as conn:
            msg_id = _persist_message(conn, campaign_id, content, rendered, 0, attempt)

        log.info("Stage 4: Cold email generated", extra={"campaign_id": str(campaign_id), "attempts": attempt})
        return OutreachMessage(
            id=uuid.UUID(msg_id),
            campaign_id=campaign_id,
            message_type=MessageType.COLD_EMAIL,
            channel=MessageChannel.EMAIL,
            content=content,
            rendered_body=rendered,
            generation_attempts=attempt,
        )

    raise RuntimeError(
        f"Stage 4: Cold email generation failed after {max_attempts + 1} attempts. "
        f"Last error: {last_error}"
    )


def _inject_error_context(original_msg: str, error: str) -> str:
    return (
        original_msg
        + f"\n\n---\nPREVIOUS ATTEMPT FAILED. Fix and retry.\nError: {error}\n---"
    )


def _render_cold_email(content: dict) -> str:
    # Strip any model-written sign-off from the closing so the fixed
    # SIGNATURE_BLOCK isn't duplicated (e.g. a doubled "Best regards,").
    closing = strip_trailing_signoff(content.get("closing", ""))
    parts = [
        f"Subject: {content.get('subject', '')}",
        "",
        content.get("opening", ""),
        "",
        content.get("observation", ""),
        "",
        content.get("bottleneck", ""),
        "",
        content.get("ai_opportunity", ""),
        "",
        content.get("expected_outcome", ""),
        "",
        content.get("cta", ""),
    ]
    if closing:
        parts += ["", closing]
    parts += ["", SIGNATURE_BLOCK]
    return "\n".join(parts)
