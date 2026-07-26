"""APScheduler job — send due follow-up emails for active campaigns.

For each active, non-paused campaign whose cold email was sent and whose prospect
has NOT replied, this sends any approved follow-up whose scheduled day has arrived
(follow-up 1 at day 3, follow-up 2 at day 7 after the cold email). Follow-ups go
out as replies in the original Gmail thread. When a campaign has no more approved
unsent follow-ups, it is marked completed.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from src.config import load_config
from src.memory.db import get_connection
from src.utils.logging import get_logger
from employees.sdr_002.stages.stage_06_sequence import FOLLOWUP_SEND_DAYS
from employees.sdr_002.tools.gmail_client import send_reply

log = get_logger(__name__)

_NVP_RE = re.compile(r"^\s*\[New Value Point:.*\]\s*$")


# ---------------------------------------------------------------------------
# Body / subject extraction (honour reviewer edits in rendered_body, but never
# leak the internal [New Value Point] annotation to the prospect)
# ---------------------------------------------------------------------------

def _sendable_body(rendered_body: str) -> str:
    lines = []
    for ln in rendered_body.split("\n"):
        if ln.startswith("Subject:"):
            continue
        if _NVP_RE.match(ln):
            continue
        lines.append(ln)
    return "\n".join(lines).strip()


def _subject(rendered_body: str, content: dict) -> str:
    for ln in rendered_body.split("\n"):
        if ln.startswith("Subject:"):
            return ln[len("Subject:"):].strip()
    return (content or {}).get("subject", "Following up")


# ---------------------------------------------------------------------------
# DB helpers
# ---------------------------------------------------------------------------

def _fetch_due_candidates() -> list[dict]:
    """Approved, unsent follow-ups for active/non-paused/no-reply campaigns."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT m.id AS message_id, m.message_type, m.content, m.rendered_body,
                       oc.id AS campaign_id,
                       cold.sent_at AS cold_sent_at,
                       cr.gmail_thread_id,
                       dp.public_contact_info AS recipient
                FROM outreach_messages m
                JOIN outreach_campaigns oc ON oc.id = m.campaign_id
                JOIN outreach_messages cold
                    ON cold.campaign_id = oc.id AND cold.message_type = 'cold_email'
                LEFT JOIN crm_activity_records cr ON cr.campaign_id = oc.id
                LEFT JOIN decision_maker_profiles dp ON dp.id = oc.decision_maker_id
                WHERE oc.status = 'active'
                  AND oc.paused = false
                  AND m.message_type IN ('email_followup_1', 'email_followup_2')
                  AND m.approval_status IN ('approved', 'edited')
                  AND m.send_status = 'not_sent'
                  AND cold.send_status = 'sent'
                  AND cold.sent_at IS NOT NULL
                  AND NOT EXISTS (
                      SELECT 1 FROM inbound_replies ir WHERE ir.campaign_id = oc.id
                  )
                ORDER BY oc.id, m.sequence_position
                """
            )
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, row)) for row in cur.fetchall()]


def _mark_message_sent(message_id: str, gmail_id: str) -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE outreach_messages
                SET send_status = 'sent', sent_at = now(), gmail_message_id = %s
                WHERE id = %s::uuid
                """,
                (gmail_id or None, str(message_id)),
            )


def _complete_finished_campaigns() -> None:
    """Mark active campaigns done once no approved follow-up remains unsent,
    or a reply has arrived."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE outreach_campaigns oc
                SET status = 'completed', updated_at = now()
                WHERE oc.status = 'active'
                  AND (
                      EXISTS (SELECT 1 FROM inbound_replies ir WHERE ir.campaign_id = oc.id)
                      OR NOT EXISTS (
                          SELECT 1 FROM outreach_messages m
                          WHERE m.campaign_id = oc.id
                            AND m.message_type IN ('email_followup_1', 'email_followup_2')
                            AND m.approval_status IN ('approved', 'edited')
                            AND m.send_status = 'not_sent'
                      )
                  )
                  AND EXISTS (
                      SELECT 1 FROM outreach_messages c
                      WHERE c.campaign_id = oc.id AND c.message_type = 'cold_email'
                        AND c.send_status = 'sent'
                  )
                """
            )


# ---------------------------------------------------------------------------
# Core job
# ---------------------------------------------------------------------------

def send_due_followups() -> None:
    """Send every follow-up whose scheduled day has arrived. Best-effort."""
    try:
        config = load_config()
        if not config.gmail_enabled:
            log.debug("Gmail not configured — skipping follow-up sender")
            return

        candidates = _fetch_due_candidates()
        now = datetime.now(timezone.utc)
        sent = 0

        for c in candidates:
            cold_sent_at = c["cold_sent_at"]
            if cold_sent_at is None:
                continue
            if cold_sent_at.tzinfo is None:
                cold_sent_at = cold_sent_at.replace(tzinfo=timezone.utc)

            days = FOLLOWUP_SEND_DAYS.get(c["message_type"])
            if days is None:
                continue
            if now < cold_sent_at + timedelta(days=days):
                continue  # not due yet

            recipient = (c.get("recipient") or "").strip()
            thread_id = c.get("gmail_thread_id")
            if not recipient or "@" not in recipient or not thread_id:
                log.warning(
                    "Follow-up skipped — missing recipient or thread",
                    extra={"campaign_id": str(c["campaign_id"]), "message_type": c["message_type"]},
                )
                continue

            content = c["content"] if isinstance(c["content"], dict) else {}
            body = _sendable_body(c["rendered_body"])
            subject = _subject(c["rendered_body"], content)

            try:
                gmail_id, _ = send_reply(config, recipient, subject, body, thread_id)
                _mark_message_sent(str(c["message_id"]), gmail_id)
                sent += 1
                log.info(
                    "Follow-up sent",
                    extra={
                        "campaign_id": str(c["campaign_id"]),
                        "message_type": c["message_type"],
                        "recipient": recipient,
                    },
                )
            except Exception as exc:
                log.error(
                    "Follow-up send failed",
                    extra={"campaign_id": str(c["campaign_id"]), "error": str(exc)},
                )

        _complete_finished_campaigns()
        if sent:
            log.info("Follow-up sender: %d follow-up(s) sent", sent)

    except Exception as exc:
        log.error("Follow-up sender job failed", extra={"error": str(exc)})


def register_sequence_sender(scheduler: AsyncIOScheduler) -> None:
    """Add the follow-up sender job (every 30 min) to an existing scheduler."""

    async def _job() -> None:
        try:
            import asyncio
            await asyncio.to_thread(send_due_followups)
        except Exception as exc:
            log.error("Sequence sender job error", extra={"error": str(exc)})

    scheduler.add_job(
        _job,
        trigger=IntervalTrigger(minutes=30),
        id="sequence_followup_sender",
        replace_existing=True,
    )
    log.info("APScheduler: follow-up sequence sender registered (every 30 min)")
