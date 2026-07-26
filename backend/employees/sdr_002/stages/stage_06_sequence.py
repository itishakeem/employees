"""Stage 6 — Multi-Step Follow-up Sequence Generation.

Generates email_followup_1 and email_followup_2 in a single Claude call using
email-sequence.md. Each message must have a distinct new_value_point (Principle X).
Persists OutreachSequence with a 3-step schedule (cold + 2 follow-ups).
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

_PROMPT = Path(__file__).parent.parent / "prompts" / "email-sequence.md"

_SEQUENCE_TYPE_MAP = {
    "followup_1": MessageType.EMAIL_FOLLOWUP_1,
    "followup_2": MessageType.EMAIL_FOLLOWUP_2,
}

_SEQUENCE_POSITIONS = {
    "followup_1": 1,
    "followup_2": 2,
}

# Cold email at day 0, then two follow-ups (sent only if no reply).
_DEFAULT_SCHEDULE = [
    {"step": 0, "message_type": "cold_email", "recommended_send_day": 0},
    {"step": 1, "message_type": "email_followup_1", "recommended_send_day": 3},
    {"step": 2, "message_type": "email_followup_2", "recommended_send_day": 7},
]

# Follow-up send offsets (days after the cold email) used by the scheduler.
FOLLOWUP_SEND_DAYS = {
    "email_followup_1": 3,
    "email_followup_2": 7,
}


def _fetch_cold_email_observation(campaign_id: uuid.UUID) -> str:
    """Fetch the observation field from the cold email to pass as cold_email_summary."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT content FROM outreach_messages
                WHERE campaign_id = %s::uuid AND message_type = 'cold_email'
                ORDER BY created_at ASC LIMIT 1
                """,
                (str(campaign_id),),
            )
            row = cur.fetchone()
    if row is None:
        return "Not available"
    content = row[0] if isinstance(row[0], dict) else json.loads(row[0])
    observation = content.get("observation", "")
    bottleneck = content.get("bottleneck", "")
    return f"{observation}\n{bottleneck}".strip() or "Not available"


def _build_user_message(ctx: PersonalizationContext, cold_email_summary: str) -> str:
    return f"""Generate the complete email follow-up sequence using verified BDR data:

Company Name: {ctx.company_name}
Industry: {ctx.industry}
Decision Maker Role: {ctx.decision_maker_role or "Not specified"}
Primary Bottleneck: {ctx.primary_bottleneck}
Primary AI Opportunity: {ctx.primary_ai_opportunity}
Expected Business Outcome: {ctx.expected_business_outcome}
ROI Estimate: {ctx.roi_estimate or "Not specified"}
Meeting Booking URL: {ctx.meeting_booking_url}
Tone: {ctx.tone}

Cold Email Summary (do not repeat this value proposition verbatim):
{cold_email_summary}"""


def _validate_cross_uniqueness(followup_contents: dict[str, dict]) -> None:
    """Ensure all three new_value_points are distinct (Principle X)."""
    nvps = {
        key: content.get("new_value_point", "").strip().lower()
        for key, content in followup_contents.items()
    }
    seen: set[str] = set()
    for key, nvp in nvps.items():
        if nvp in seen:
            raise ValueError(
                f"Duplicate new_value_point in sequence: {key!r} repeats a prior value."
            )
        seen.add(nvp)


def _persist_sequence_messages(
    conn,
    campaign_id: uuid.UUID,
    followup_contents: dict[str, dict],
    attempts: int,
) -> dict[str, str]:
    """Persist all three follow-up OutreachMessage rows. Returns key → msg_id map."""
    msg_ids: dict[str, str] = {}
    for key, content in followup_contents.items():
        message_type = _SEQUENCE_TYPE_MAP[key]
        sequence_position = _SEQUENCE_POSITIONS[key]
        msg_id = str(uuid.uuid4())
        rendered = _render_followup(content)
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO outreach_messages
                    (id, campaign_id, message_type, channel, sequence_position,
                     content, rendered_body, generation_attempts)
                VALUES (%s, %s::uuid, %s, %s, %s, %s, %s, %s)
                """,
                (
                    msg_id,
                    str(campaign_id),
                    str(message_type),
                    str(MessageChannel.EMAIL),
                    sequence_position,
                    json.dumps(content),
                    rendered,
                    attempts,
                ),
            )
        msg_ids[key] = msg_id
    return msg_ids


def _persist_sequence(conn, campaign_id: uuid.UUID) -> str:
    seq_id = str(uuid.uuid4())
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO outreach_sequences (id, campaign_id, schedule, current_step)
            VALUES (%s, %s::uuid, %s, 0)
            ON CONFLICT (campaign_id) DO UPDATE
            SET schedule = EXCLUDED.schedule
            """,
            (seq_id, str(campaign_id), json.dumps(_DEFAULT_SCHEDULE)),
        )
    return seq_id


def _render_followup(content: dict) -> str:
    # Strip any model-written sign-off from the body so the fixed
    # SIGNATURE_BLOCK isn't duplicated.
    body = strip_trailing_signoff(content.get("message_body", ""))
    parts = [
        f"Subject: {content.get('subject', '')}",
        "",
        f"[New Value Point: {content.get('new_value_point', '')}]",
        "",
        body,
        "",
        SIGNATURE_BLOCK,
    ]
    return "\n".join(parts)


def generate_sequence(
    campaign_id: uuid.UUID,
    ctx: PersonalizationContext,
    config: Config,
) -> list[OutreachMessage]:
    """Generate, validate, and persist the 3-message follow-up sequence.

    Returns list: [email_followup_1, email_followup_2].
    """
    client = SDRClaudeClient(config)
    cold_email_summary = _fetch_cold_email_observation(campaign_id)
    user_msg = _build_user_message(ctx, cold_email_summary)
    max_attempts = config.sdr_max_regeneration_attempts
    last_error: Exception | None = None

    for attempt in range(1, max_attempts + 2):
        try:
            raw = client.complete(user_message=user_msg, system_prompt_path=_PROMPT)
            parsed = extract_json(raw)
        except (json.JSONDecodeError, ValueError) as exc:
            last_error = exc
            log.warning("Stage 6: JSON parse failed", extra={"attempt": attempt, "error": str(exc)})
            if attempt > max_attempts:
                break
            user_msg += f"\n\n---\nPREVIOUS ATTEMPT: invalid JSON: {exc}. Return ONLY valid JSON.\n---"
            continue

        # Extract the two follow-up sub-dicts
        followup_contents: dict[str, dict] = {}
        parse_error = False
        for key in ("followup_1", "followup_2"):
            sub = parsed.get(key)
            if not isinstance(sub, dict):
                err = f"Missing or invalid key {key!r} in response."
                last_error = ValueError(err)
                log.warning("Stage 6: structure error", extra={"attempt": attempt, "error": err})
                parse_error = True
                break
            followup_contents[key] = sub

        if parse_error:
            if attempt > max_attempts:
                break
            user_msg += f"\n\n---\nPREVIOUS ATTEMPT FAILED: {last_error}. Fix and retry.\n---"
            continue

        # Per-message structural + content validation
        validation_error: Exception | None = None
        for key, content in followup_contents.items():
            message_type_str = str(_SEQUENCE_TYPE_MAP[key])
            try:
                structural_validator.validate(message_type_str, content)
                content_validator.validate(message_type_str, content)
            except Exception as exc:
                validation_error = exc
                break

        if validation_error:
            last_error = validation_error
            log.warning("Stage 6: validation failed", extra={"attempt": attempt, "error": str(validation_error)})
            if attempt > max_attempts:
                break
            user_msg += f"\n\n---\nPREVIOUS ATTEMPT FAILED: {validation_error}. Fix and retry.\n---"
            continue

        # Cross-uniqueness check (Principle X)
        try:
            _validate_cross_uniqueness(followup_contents)
        except ValueError as exc:
            last_error = exc
            log.warning("Stage 6: cross-uniqueness failed", extra={"attempt": attempt, "error": str(exc)})
            if attempt > max_attempts:
                break
            user_msg += (
                f"\n\n---\nPREVIOUS ATTEMPT FAILED: {exc}. "
                "Each new_value_point MUST be unique across all three messages.\n---"
            )
            continue

        # Persist messages + sequence in one transaction
        with get_connection() as conn:
            msg_ids = _persist_sequence_messages(conn, campaign_id, followup_contents, attempt)
            _persist_sequence(conn, campaign_id)

        log.info(
            "Stage 6: sequence generated",
            extra={"campaign_id": str(campaign_id), "attempts": attempt},
        )

        messages = []
        for key in ("followup_1", "followup_2"):
            content = followup_contents[key]
            messages.append(
                OutreachMessage(
                    id=uuid.UUID(msg_ids[key]),
                    campaign_id=campaign_id,
                    message_type=_SEQUENCE_TYPE_MAP[key],
                    channel=MessageChannel.EMAIL,
                    sequence_position=_SEQUENCE_POSITIONS[key],
                    content=content,
                    rendered_body=_render_followup(content),
                    generation_attempts=attempt,
                )
            )
        return messages

    raise RuntimeError(
        f"Stage 6: sequence generation failed after {max_attempts + 1} attempts. "
        f"Last error: {last_error}"
    )
