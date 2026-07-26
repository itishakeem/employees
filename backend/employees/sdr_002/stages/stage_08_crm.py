"""Stage 8 — CRM Activity Record Generation.

Generates an outreach_summary narrative via Claude and persists a
crm_activity_records row. Derives channels_used and message_types_generated
by querying the campaign's persisted OutreachMessages.
"""
from __future__ import annotations

import json
import uuid
from pathlib import Path

from src.config import Config
from src.memory.db import get_connection
from src.utils.logging import get_logger
from employees.sdr_002.models.personalization import PersonalizationContext
from employees.sdr_002.tools.claude_client import SDRClaudeClient, extract_json

log = get_logger(__name__)

_PROMPT = Path(__file__).parent.parent / "prompts" / "crm-record.md"

_CHANNEL_MAP = {
    "cold_email": "email",
    "email_followup_1": "email",
    "email_followup_2": "email",
    "email_breakup": "email",
    "linkedin_connection": "linkedin",
    "linkedin_followup": "linkedin",
    "call_notes": None,  # not a send channel
}


def _fetch_campaign_messages(campaign_id: uuid.UUID) -> list[dict]:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT message_type, channel FROM outreach_messages WHERE campaign_id = %s::uuid;",
                (str(campaign_id),),
            )
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, r)) for r in cur.fetchall()]


def _derive_channels(messages: list[dict]) -> list[str]:
    seen: list[str] = []
    for m in messages:
        ch = _CHANNEL_MAP.get(m.get("message_type", "")) or m.get("channel", "")
        if ch and ch not in seen:
            seen.append(ch)
    return seen


def _fetch_campaign_approval_status(campaign_id: uuid.UUID) -> str:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT status FROM outreach_campaigns WHERE id = %s::uuid;",
                (str(campaign_id),),
            )
            row = cur.fetchone()
    return row[0] if row else "pending_approval"


def _build_user_message(ctx: PersonalizationContext, messages: list[dict], score: int | None) -> str:
    channels_used = ", ".join(_derive_channels(messages)) or "email"
    message_types = ", ".join(m["message_type"] for m in messages)
    return f"""Generate the CRM outreach summary narrative using this verified data:

Company Name: {ctx.company_name}
Industry: {ctx.industry}
Decision Maker Name: {ctx.decision_maker_name or "Not specified"}
Decision Maker Role: {ctx.decision_maker_role}
Channels Used: {channels_used}
Message Types Generated: {message_types}
Primary Bottleneck: {ctx.primary_bottleneck}
AI Opportunity: {ctx.primary_ai_opportunity}
Outreach Confidence Score: {score if score is not None else "N/A"}"""


def _persist_crm_record(
    campaign_id: uuid.UUID,
    ctx: PersonalizationContext,
    outreach_summary: str,
    channels_used: list[str],
    message_types_generated: list[str],
    approval_status: str,
) -> str:
    crm_id = str(uuid.uuid4())
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO crm_activity_records
                    (id, campaign_id, company_name, decision_maker_name, decision_maker_role,
                     channels_used, message_types_generated, outreach_summary, approval_status)
                VALUES (%s, %s::uuid, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (campaign_id) DO UPDATE
                SET outreach_summary = EXCLUDED.outreach_summary,
                    approval_status  = EXCLUDED.approval_status,
                    updated_at       = now()
                """,
                (
                    crm_id,
                    str(campaign_id),
                    ctx.company_name,
                    ctx.decision_maker_name,
                    ctx.decision_maker_role,
                    channels_used,
                    message_types_generated,
                    outreach_summary,
                    approval_status,
                ),
            )
    return crm_id


def generate_crm_record(
    campaign_id: uuid.UUID,
    ctx: PersonalizationContext,
    config: Config,
) -> str:
    """Generate outreach_summary via Claude and persist CRM record.

    Returns the crm_activity_records row id.
    """
    client = SDRClaudeClient(config)
    messages = _fetch_campaign_messages(campaign_id)
    approval_status = _fetch_campaign_approval_status(campaign_id)

    # Derive channels and types for the CRM row
    channels_used = _derive_channels(messages)
    message_types_generated = list({m["message_type"] for m in messages})

    # Fetch current confidence score from campaign
    score: int | None = None
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT outreach_confidence_score FROM outreach_campaigns WHERE id = %s::uuid;",
                (str(campaign_id),),
            )
            row = cur.fetchone()
            if row:
                score = row[0]

    user_msg = _build_user_message(ctx, messages, score)
    max_attempts = config.sdr_max_regeneration_attempts
    last_error: Exception | None = None

    for attempt in range(1, max_attempts + 2):
        try:
            raw = client.complete(user_message=user_msg, system_prompt_path=_PROMPT)
            parsed = extract_json(raw)
        except (json.JSONDecodeError, ValueError) as exc:
            last_error = exc
            log.warning("Stage 8: JSON parse failed", extra={"attempt": attempt, "error": str(exc)})
            if attempt > max_attempts:
                break
            user_msg += f"\n\n---\nPREVIOUS ATTEMPT: invalid JSON: {exc}. Return ONLY valid JSON.\n---"
            continue

        outreach_summary = parsed.get("outreach_summary", "").strip()
        if not outreach_summary:
            err = "outreach_summary field is empty"
            last_error = ValueError(err)
            log.warning("Stage 8: empty summary", extra={"attempt": attempt})
            if attempt > max_attempts:
                break
            user_msg += f"\n\n---\nPREVIOUS ATTEMPT FAILED: {err}. Include outreach_summary.\n---"
            continue

        # Enforce max length (500 chars as per T050)
        if len(outreach_summary) > 500:
            outreach_summary = outreach_summary[:497] + "..."

        crm_id = _persist_crm_record(
            campaign_id,
            ctx,
            outreach_summary,
            channels_used,
            message_types_generated,
            approval_status,
        )

        log.info(
            "Stage 8: CRM record generated",
            extra={"campaign_id": str(campaign_id), "crm_id": crm_id, "attempts": attempt},
        )
        return crm_id

    raise RuntimeError(
        f"Stage 8: CRM generation failed after {max_attempts + 1} attempts. Last error: {last_error}"
    )
