"""Stage 5 — LinkedIn Message Generation.

Generates both linkedin_connection and linkedin_followup messages.
The follow-up receives the connection message as prior context to ensure
distinct value (Principle X).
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
from employees.sdr_002.validation import content as content_validator
from employees.sdr_002.validation import structural as structural_validator

log = get_logger(__name__)

_PROMPT_CONNECTION = Path(__file__).parent.parent / "prompts" / "linkedin-connection.md"
_PROMPT_FOLLOWUP = Path(__file__).parent.parent / "prompts" / "linkedin-followup.md"


def _user_msg_connection(ctx: PersonalizationContext) -> str:
    return f"""Generate a LinkedIn connection request message using this verified BDR data:

Company Name: {ctx.company_name}
Industry: {ctx.industry}
Decision Maker Name: {ctx.decision_maker_name or "Not specified — use role"}
Decision Maker Role: {ctx.decision_maker_role}
Primary Bottleneck: {ctx.primary_bottleneck}
Tone: {ctx.tone}"""


def _user_msg_followup(ctx: PersonalizationContext, connection_summary: str) -> str:
    return f"""Generate a LinkedIn follow-up message after a connection was accepted.

Company Name: {ctx.company_name}
Decision Maker Role: {ctx.decision_maker_role}
Primary AI Opportunity: {ctx.primary_ai_opportunity}
Expected Business Outcome: {ctx.expected_business_outcome}
Meeting Booking URL: {ctx.meeting_booking_url}
Tone: {ctx.tone}
Prior Message Summary: {connection_summary}"""


def _persist_linkedin_message(
    conn,
    campaign_id: uuid.UUID,
    message_type: MessageType,
    content: dict,
    attempts: int,
) -> str:
    msg_id = str(uuid.uuid4())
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
                message_type,
                MessageChannel.LINKEDIN,
                json.dumps(content),
                content.get("message_body", ""),
                attempts,
            ),
        )
    return msg_id


def _generate_one(
    client: SDRClaudeClient,
    user_msg: str,
    prompt_path: Path,
    message_type: MessageType,
    config: Config,
) -> dict:
    max_attempts = config.sdr_max_regeneration_attempts
    last_error: Exception | None = None

    for attempt in range(1, max_attempts + 2):
        try:
            raw = client.complete(user_message=user_msg, system_prompt_path=prompt_path)
            content = extract_json(raw)
        except (json.JSONDecodeError, ValueError) as exc:
            last_error = exc
            if attempt > max_attempts:
                break
            user_msg += f"\n\n---\nPREVIOUS ATTEMPT: invalid JSON: {exc}. Fix and retry.\n---"
            continue

        try:
            structural_validator.validate(message_type, content)
            content_validator.validate(message_type, content)
        except Exception as exc:
            last_error = exc
            if attempt > max_attempts:
                break
            user_msg += f"\n\n---\nPREVIOUS ATTEMPT FAILED: {exc}. Fix and retry.\n---"
            continue

        log.info("Stage 5: LinkedIn message generated", extra={"type": message_type, "attempts": attempt})
        return content

    raise RuntimeError(
        f"Stage 5: {message_type} generation failed after {max_attempts + 1} attempts. "
        f"Last error: {last_error}"
    )


def generate_linkedin_messages(
    campaign_id: uuid.UUID,
    ctx: PersonalizationContext,
    config: Config,
) -> tuple[OutreachMessage, OutreachMessage]:
    """Generate and persist linkedin_connection + linkedin_followup."""
    client = SDRClaudeClient(config)

    # Connection message
    connection_content = _generate_one(
        client,
        _user_msg_connection(ctx),
        _PROMPT_CONNECTION,
        MessageType.LINKEDIN_CONNECTION,
        config,
    )
    connection_summary = connection_content.get("message_body", "")

    # Follow-up — receives connection message as prior context
    followup_content = _generate_one(
        client,
        _user_msg_followup(ctx, connection_summary),
        _PROMPT_FOLLOWUP,
        MessageType.LINKEDIN_FOLLOWUP,
        config,
    )

    with get_connection() as conn:
        conn_id = _persist_linkedin_message(
            conn, campaign_id, MessageType.LINKEDIN_CONNECTION, connection_content, 1
        )
        fu_id = _persist_linkedin_message(
            conn, campaign_id, MessageType.LINKEDIN_FOLLOWUP, followup_content, 1
        )

    connection_msg = OutreachMessage(
        id=uuid.UUID(conn_id),
        campaign_id=campaign_id,
        message_type=MessageType.LINKEDIN_CONNECTION,
        channel=MessageChannel.LINKEDIN,
        content=connection_content,
        rendered_body=connection_content.get("message_body", ""),
    )
    followup_msg = OutreachMessage(
        id=uuid.UUID(fu_id),
        campaign_id=campaign_id,
        message_type=MessageType.LINKEDIN_FOLLOWUP,
        channel=MessageChannel.LINKEDIN,
        content=followup_content,
        rendered_body=followup_content.get("message_body", ""),
    )
    return connection_msg, followup_msg
