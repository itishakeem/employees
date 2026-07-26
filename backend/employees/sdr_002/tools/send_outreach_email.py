"""Background task: send the approved cold email for a campaign via Gmail."""
from __future__ import annotations

import json

from src.config import load_config
from src.memory.db import get_connection
from src.utils.logging import get_logger
from employees.sdr_002.tools.gmail_client import send_email

log = get_logger(__name__)


# ---------------------------------------------------------------------------
# DB helpers
# ---------------------------------------------------------------------------

def _fetch_cold_email(campaign_id: str) -> dict | None:
    """Return {content: dict, rendered_body: str} for the approved cold email, or None."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT content, rendered_body
                FROM outreach_messages
                WHERE campaign_id = %s::uuid
                  AND message_type = 'cold_email'
                  AND approval_status IN ('approved', 'edited')
                LIMIT 1
                """,
                (campaign_id,),
            )
            row = cur.fetchone()
    if row is None:
        return None
    content = row[0] if isinstance(row[0], dict) else json.loads(row[0])
    return {"content": content, "rendered_body": row[1]}


def _fetch_recipient_email(campaign_id: str) -> str | None:
    """Return the decision maker's public contact email for this campaign, or None."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT dp.public_contact_info
                FROM outreach_campaigns oc
                JOIN decision_maker_profiles dp ON dp.id = oc.decision_maker_id
                WHERE oc.id = %s::uuid
                """,
                (campaign_id,),
            )
            row = cur.fetchone()
    if row is None or not row[0]:
        return None
    return row[0].strip()


def _mark_sent(campaign_id: str, thread_id: str, gmail_id: str) -> None:
    """Record the cold email as sent on both the CRM record and the message row.

    The cold email message's sent_at is the anchor the follow-up scheduler uses
    to time day-3 / day-7 sends.
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE crm_activity_records
                SET send_status = 'sent', gmail_thread_id = %s, updated_at = now()
                WHERE campaign_id = %s::uuid
                """,
                (thread_id or None, campaign_id),
            )
            cur.execute(
                """
                UPDATE outreach_messages
                SET send_status = 'sent', sent_at = now(), gmail_message_id = %s
                WHERE campaign_id = %s::uuid AND message_type = 'cold_email'
                """,
                (gmail_id or None, campaign_id),
            )
            # Cold email is out → campaign is now an active sequence.
            cur.execute(
                """
                UPDATE outreach_campaigns
                SET status = 'active', updated_at = now()
                WHERE id = %s::uuid AND status IN ('pending_approval', 'ready_to_send')
                """,
                (campaign_id,),
            )


# ---------------------------------------------------------------------------
# Public background task
# ---------------------------------------------------------------------------

def send_campaign_cold_email(campaign_id: str) -> None:
    """Fetch the approved cold email and deliver it via Gmail.

    Called as a FastAPI BackgroundTask after a campaign transitions to
    ready_to_send. Failures are logged but do not raise so the HTTP response
    already returned to the approver is not affected.
    """
    config = load_config()

    if not config.gmail_enabled:
        log.warning(
            "Gmail not configured — skipping email delivery",
            extra={"campaign_id": campaign_id},
        )
        return

    try:
        msg = _fetch_cold_email(campaign_id)
        if not msg:
            log.warning(
                "No approved cold email found for campaign",
                extra={"campaign_id": campaign_id},
            )
            return

        recipient = _fetch_recipient_email(campaign_id)
        if not recipient or "@" not in recipient:
            log.warning(
                "No valid recipient email on decision maker profile",
                extra={"campaign_id": campaign_id, "contact_info": recipient},
            )
            return

        content = msg["content"]
        subject = content.get("subject", "TechNova Partnership Opportunity")

        # rendered_body starts with "Subject: <subject>\n\n<body>"; strip the header line
        rendered = msg["rendered_body"]
        lines = rendered.split("\n")
        body = "\n".join(lines[2:]).strip() if len(lines) > 2 else rendered

        gmail_id, thread_id = send_email(config, recipient, subject, body)
        _mark_sent(campaign_id, thread_id, gmail_id)

        log.info(
            "Cold email delivered",
            extra={
                "campaign_id": campaign_id,
                "recipient": recipient,
                "gmail_id": gmail_id,
                "thread_id": thread_id,
            },
        )

    except Exception as exc:
        log.error(
            "Cold email delivery failed",
            extra={"campaign_id": campaign_id, "error": str(exc)},
        )
