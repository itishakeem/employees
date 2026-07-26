"""Inbound reply endpoints — prospect replies detected from Gmail inbox.

GET  /api/replies               — list replies (pending_review first)
GET  /api/replies/{id}          — single reply detail
POST /api/replies/{id}/approve  — approve draft and send
POST /api/replies/{id}/edit     — replace draft content and send
POST /api/replies/{id}/dismiss  — mark as dismissed (no reply needed)
"""
from __future__ import annotations

import asyncio
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from api.deps import get_current_user
from api.models.shared import wrap_response, error_response
from src.config import load_config
from src.memory.db import get_connection
from src.utils.logging import get_logger

log = get_logger(__name__)
router = APIRouter(prefix="/api/replies", tags=["replies"])


# ---------------------------------------------------------------------------
# DB helpers
# ---------------------------------------------------------------------------

def _serialize(d: dict) -> dict:
    out = {}
    for k, v in d.items():
        if isinstance(v, uuid.UUID):
            out[k] = str(v)
        elif hasattr(v, "isoformat"):
            out[k] = v.isoformat()
        else:
            out[k] = v
    return out


def _fetch_replies(status_filter: str | None = None) -> list[dict]:
    with get_connection() as conn:
        with conn.cursor() as cur:
            if status_filter:
                cur.execute(
                    """
                    SELECT ir.*, qc.company_name, dp.full_name AS decision_maker_name
                    FROM inbound_replies ir
                    JOIN outreach_campaigns oc ON ir.campaign_id = oc.id
                    JOIN qualified_companies qc ON oc.company_id = qc.id
                    LEFT JOIN decision_maker_profiles dp ON oc.decision_maker_id = dp.id
                    WHERE ir.status = %s
                    ORDER BY ir.received_at DESC
                    """,
                    (status_filter,),
                )
            else:
                cur.execute(
                    """
                    SELECT ir.*, qc.company_name, dp.full_name AS decision_maker_name
                    FROM inbound_replies ir
                    JOIN outreach_campaigns oc ON ir.campaign_id = oc.id
                    JOIN qualified_companies qc ON oc.company_id = qc.id
                    LEFT JOIN decision_maker_profiles dp ON oc.decision_maker_id = dp.id
                    ORDER BY
                        CASE ir.status
                            WHEN 'pending_review' THEN 0
                            WHEN 'approved' THEN 1
                            WHEN 'sent' THEN 2
                            WHEN 'dismissed' THEN 3
                        END,
                        ir.received_at DESC
                    """
                )
            cols = [d[0] for d in cur.description]
            return [_serialize(dict(zip(cols, row))) for row in cur.fetchall()]


def _fetch_reply(reply_id: str) -> dict | None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT ir.*, qc.company_name, dp.full_name AS decision_maker_name,
                       om.rendered_body AS original_email_body
                FROM inbound_replies ir
                JOIN outreach_campaigns oc ON ir.campaign_id = oc.id
                JOIN qualified_companies qc ON oc.company_id = qc.id
                LEFT JOIN decision_maker_profiles dp ON oc.decision_maker_id = dp.id
                LEFT JOIN outreach_messages om
                    ON om.campaign_id = ir.campaign_id
                    AND om.message_type = 'cold_email'
                    AND om.approval_status IN ('approved', 'edited')
                WHERE ir.id = %s::uuid
                """,
                (reply_id,),
            )
            row = cur.fetchone()
            if row is None:
                return None
            cols = [d[0] for d in cur.description]
            return _serialize(dict(zip(cols, row)))


def _update_reply_status(reply_id: str, new_status: str, sent_at=None) -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE inbound_replies
                SET status = %s, sent_at = %s, updated_at = now()
                WHERE id = %s::uuid
                """,
                (new_status, sent_at, reply_id),
            )


def _update_reply_draft(reply_id: str, new_draft: str) -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE inbound_replies SET draft_reply = %s, updated_at = now() WHERE id = %s::uuid;",
                (new_draft, reply_id),
            )


def _fetch_campaign_subject(campaign_id: str) -> str:
    """Get the original email subject for use in the reply."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT content->>'subject'
                FROM outreach_messages
                WHERE campaign_id = %s::uuid AND message_type = 'cold_email'
                LIMIT 1
                """,
                (campaign_id,),
            )
            row = cur.fetchone()
            return row[0] if row and row[0] else "TechNova Partnership Opportunity"


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("")
async def list_replies(
    status: Optional[str] = None,
    _user: dict = Depends(get_current_user),
):
    """List inbound replies, optionally filtered by status."""
    replies = await asyncio.to_thread(_fetch_replies, status)
    return wrap_response(replies)


@router.get("/{reply_id}")
async def get_reply(
    reply_id: str,
    _user: dict = Depends(get_current_user),
):
    """Get full detail for a single inbound reply."""
    reply = await asyncio.to_thread(_fetch_reply, reply_id)
    if not reply:
        raise HTTPException(status_code=404, detail="Reply not found.")
    return wrap_response(reply)


class EditRequest(BaseModel):
    draft_reply: str


@router.post("/{reply_id}/approve")
async def approve_reply(
    reply_id: str,
    _user: dict = Depends(get_current_user),
):
    """Approve the AI draft and send it to the prospect."""
    reply = await asyncio.to_thread(_fetch_reply, reply_id)
    if not reply:
        raise HTTPException(status_code=404, detail="Reply not found.")
    if reply["status"] != "pending_review":
        return error_response(
            f"Reply is not pending review (current: {reply['status']}).",
            status.HTTP_409_CONFLICT,
        )

    return await _send_reply(reply_id, reply, reply["draft_reply"])


@router.post("/{reply_id}/edit")
async def edit_and_send_reply(
    reply_id: str,
    body: EditRequest,
    _user: dict = Depends(get_current_user),
):
    """Replace the draft with edited content and send it."""
    reply = await asyncio.to_thread(_fetch_reply, reply_id)
    if not reply:
        raise HTTPException(status_code=404, detail="Reply not found.")
    if reply["status"] != "pending_review":
        return error_response(
            f"Reply is not pending review (current: {reply['status']}).",
            status.HTTP_409_CONFLICT,
        )

    await asyncio.to_thread(_update_reply_draft, reply_id, body.draft_reply)
    reply["draft_reply"] = body.draft_reply
    return await _send_reply(reply_id, reply, body.draft_reply)


@router.post("/{reply_id}/dismiss")
async def dismiss_reply(
    reply_id: str,
    _user: dict = Depends(get_current_user),
):
    """Dismiss the reply — no response will be sent."""
    reply = await asyncio.to_thread(_fetch_reply, reply_id)
    if not reply:
        raise HTTPException(status_code=404, detail="Reply not found.")
    if reply["status"] not in ("pending_review",):
        return error_response(
            f"Reply cannot be dismissed (current: {reply['status']}).",
            status.HTTP_409_CONFLICT,
        )

    await asyncio.to_thread(_update_reply_status, reply_id, "dismissed")
    return wrap_response({"reply_id": reply_id, "status": "dismissed"})


async def _send_reply(reply_id: str, reply: dict, body_text: str) -> dict:
    """Send the reply via Gmail and mark it sent."""
    from datetime import datetime, timezone

    config = load_config()

    if not config.gmail_enabled:
        return error_response("Gmail not configured.", status.HTTP_503_SERVICE_UNAVAILABLE)

    from employees.sdr_002.tools.gmail_client import send_reply as gmail_send_reply

    subject = await asyncio.to_thread(_fetch_campaign_subject, reply["campaign_id"])

    try:
        _, _ = await asyncio.to_thread(
            gmail_send_reply,
            config,
            reply["prospect_email"],
            subject,
            body_text,
            reply["gmail_thread_id"],
        )
        sent_at = datetime.now(timezone.utc)
        await asyncio.to_thread(_update_reply_status, reply_id, "sent", sent_at)

        log.info(
            "Reply sent to prospect",
            extra={"reply_id": reply_id, "to": reply["prospect_email"]},
        )
        return wrap_response({"reply_id": reply_id, "status": "sent"})

    except Exception as exc:
        log.error("Reply send failed", extra={"reply_id": reply_id, "error": str(exc)})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to send reply: {exc}",
        )
