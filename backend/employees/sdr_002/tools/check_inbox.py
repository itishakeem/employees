"""Inbox poller — checks Gmail threads for prospect replies and drafts AI responses."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from src.config import load_config
from src.memory.db import get_connection
from src.utils.logging import get_logger
from employees.sdr_002.tools.gmail_client import fetch_thread_reply
from employees.sdr_002.tools.draft_reply import generate_reply_draft

log = get_logger(__name__)


def _fetch_sent_campaigns() -> list[dict]:
    """Return campaigns that were sent, have a thread_id, and have no pending/approved reply."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    cr.campaign_id,
                    cr.gmail_thread_id,
                    cr.company_name,
                    cr.decision_maker_name,
                    dp.public_contact_info AS prospect_email,
                    om.rendered_body AS original_email_body
                FROM crm_activity_records cr
                JOIN outreach_campaigns oc ON cr.campaign_id = oc.id
                LEFT JOIN decision_maker_profiles dp ON oc.decision_maker_id = dp.id
                LEFT JOIN outreach_messages om
                    ON om.campaign_id = cr.campaign_id
                    AND om.message_type = 'cold_email'
                    AND om.approval_status IN ('approved', 'edited')
                WHERE cr.send_status = 'sent'
                  AND cr.gmail_thread_id IS NOT NULL
                  AND NOT EXISTS (
                      SELECT 1 FROM inbound_replies ir
                      WHERE ir.campaign_id = cr.campaign_id
                        AND ir.status IN ('pending_review', 'approved', 'sent')
                  )
                ORDER BY cr.created_at ASC
                """
            )
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, row)) for row in cur.fetchall()]


def _message_already_processed(gmail_message_id: str) -> bool:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT 1 FROM inbound_replies WHERE gmail_message_id = %s LIMIT 1;",
                (gmail_message_id,),
            )
            return cur.fetchone() is not None


def _insert_inbound_reply(
    campaign_id: str,
    thread_id: str,
    message_id: str,
    prospect_email: str,
    received_at: str,
    prospect_message: str,
    draft_reply: str,
) -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO inbound_replies
                    (id, campaign_id, gmail_thread_id, gmail_message_id,
                     prospect_email, received_at, prospect_message, draft_reply)
                VALUES (%s, %s::uuid, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (gmail_message_id) DO NOTHING
                """,
                (
                    str(uuid.uuid4()),
                    campaign_id,
                    thread_id,
                    message_id,
                    prospect_email,
                    received_at or datetime.now(timezone.utc).isoformat(),
                    prospect_message,
                    draft_reply,
                ),
            )


def check_inbox_replies() -> None:
    """Poll Gmail for replies to sent outreach campaigns.

    Called every 5 minutes by APScheduler. Failures are caught and logged
    so the scheduler job never crashes.
    """
    try:
        config = load_config()

        if not config.gmail_enabled:
            log.debug("Gmail not configured — skipping inbox poll")
            return

        campaigns = _fetch_sent_campaigns()
        if not campaigns:
            log.debug("Inbox poll: no sent campaigns with thread IDs to check")
            return

        log.info("Inbox poll: checking %d threads", len(campaigns))
        new_replies = 0

        for campaign in campaigns:
            campaign_id = str(campaign["campaign_id"])
            thread_id = campaign["gmail_thread_id"]

            try:
                reply = fetch_thread_reply(config, thread_id, config.gmail_sender_email)
                if not reply:
                    continue

                if _message_already_processed(reply["gmail_message_id"]):
                    continue

                # Draft an AI reply
                original_body = campaign.get("original_email_body") or ""
                # Strip the "Subject: ...\n\n" header from rendered_body if present
                if original_body.startswith("Subject:"):
                    lines = original_body.split("\n", 2)
                    original_body = lines[2].strip() if len(lines) >= 3 else original_body

                draft = generate_reply_draft(
                    prospect_message=reply["body_text"],
                    original_email_body=original_body,
                    company_name=campaign.get("company_name", ""),
                    prospect_email=reply["from_email"],
                    sender_name=config.gmail_sender_name or "TechNova SDR",
                    config=config,
                )

                _insert_inbound_reply(
                    campaign_id=campaign_id,
                    thread_id=thread_id,
                    message_id=reply["gmail_message_id"],
                    prospect_email=reply["from_email"],
                    received_at=reply["received_at"],
                    prospect_message=reply["body_text"],
                    draft_reply=draft,
                )

                new_replies += 1
                log.info(
                    "New prospect reply queued for review",
                    extra={"campaign_id": campaign_id, "from": reply["from_email"]},
                )

            except Exception as exc:
                log.error(
                    "Inbox poll: error checking thread",
                    extra={"campaign_id": campaign_id, "thread_id": thread_id, "error": str(exc)},
                )

        if new_replies:
            log.info("Inbox poll complete: %d new replies queued", new_replies)

    except Exception as exc:
        log.error("Inbox poll job failed", extra={"error": str(exc)})
