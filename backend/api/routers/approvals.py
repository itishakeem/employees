"""SDR-002 approval endpoints — human review gate (Principle VIII).

POST /api/outreach/campaigns/{id}/messages/{msg_id}/approve
POST /api/outreach/campaigns/{id}/messages/{msg_id}/edit
POST /api/outreach/campaigns/{id}/messages/{msg_id}/reject
POST /api/outreach/campaigns/{id}/messages/{msg_id}/regenerate

Business rules:
- All actions require campaign.status = pending_approval (guard returns 409 otherwise)
- After approve/edit: if every message is approved or edited → campaign → ready_to_send
- After reject: campaign may remain pending_approval (other messages still pending)
- Regenerate: increments generation_attempts; if >= SDR_MAX → escalate
"""
from __future__ import annotations

import asyncio
import json
import uuid
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from pydantic import BaseModel

from api.deps import get_current_user
from api.models.shared import error_response, wrap_response
from src.config import load_config
from src.memory.db import get_connection
from src.utils.logging import get_logger
from employees.sdr_002.tools.send_outreach_email import send_campaign_cold_email

log = get_logger(__name__)
router = APIRouter(prefix="/api/outreach", tags=["approvals"])


# ---------------------------------------------------------------------------
# Request model
# ---------------------------------------------------------------------------

class ApprovalRequest(BaseModel):
    decision: str                           # approved | edited | rejected | regenerated
    edited_content: Optional[dict] = None   # required when decision = edited
    notes: Optional[str] = None


# ---------------------------------------------------------------------------
# DB helpers
# ---------------------------------------------------------------------------

def _fetch_message(message_id: str) -> dict | None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM outreach_messages WHERE id = %s::uuid;",
                (message_id,),
            )
            row = cur.fetchone()
            if row is None:
                return None
            return dict(zip([d[0] for d in cur.description], row))


def _fetch_campaign_status(campaign_id: str) -> str | None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT status FROM outreach_campaigns WHERE id = %s::uuid;",
                (campaign_id,),
            )
            row = cur.fetchone()
            return row[0] if row else None


def _fetch_campaign_for_regen(campaign_id: str) -> dict | None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT bdr_report_id, campaign_settings FROM outreach_campaigns WHERE id = %s::uuid;",
                (campaign_id,),
            )
            row = cur.fetchone()
            if row is None:
                return None
            return {"bdr_report_id": row[0], "campaign_settings": row[1]}


def _all_messages_decided(campaign_id: str) -> bool:
    """Return True if every outreach_message in the campaign is approved or edited."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT COUNT(*) FROM outreach_messages
                WHERE campaign_id = %s::uuid
                  AND approval_status NOT IN ('approved', 'edited')
                """,
                (campaign_id,),
            )
            undecided_count = cur.fetchone()[0]
    return undecided_count == 0


def _create_approval_decision(
    conn,
    message_id: str,
    decision: str,
    decided_by: str,
    edited_content: dict | None,
    notes: str | None,
) -> str:
    decision_id = str(uuid.uuid4())
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO approval_decisions
                (id, message_id, decision, edited_content, decided_by, notes)
            VALUES (%s, %s::uuid, %s, %s, %s::uuid, %s)
            """,
            (
                decision_id,
                message_id,
                decision,
                json.dumps(edited_content) if edited_content else None,
                decided_by,
                notes,
            ),
        )
    return decision_id


def _update_message_approval(
    conn,
    message_id: str,
    approval_status: str,
    new_content: dict | None = None,
) -> None:
    with conn.cursor() as cur:
        if new_content and "rendered_body" in new_content:
            # edited_content carries the edited outgoing text as a single blob —
            # persist it to rendered_body (what's displayed and actually sent),
            # not the structured `content` column (the original LLM output).
            cur.execute(
                """
                UPDATE outreach_messages
                SET approval_status = %s, rendered_body = %s, updated_at = now()
                WHERE id = %s::uuid
                """,
                (approval_status, new_content["rendered_body"], message_id),
            )
        else:
            cur.execute(
                """
                UPDATE outreach_messages
                SET approval_status = %s, updated_at = now()
                WHERE id = %s::uuid
                """,
                (approval_status, message_id),
            )


def _set_campaign_ready(campaign_id: str) -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE outreach_campaigns
                SET status = 'ready_to_send', updated_at = now()
                WHERE id = %s::uuid
                """,
                (campaign_id,),
            )


def _set_campaign_active(campaign_id: str) -> None:
    """Mark the campaign active once the cold email is approved (sequence live)."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE outreach_campaigns
                SET status = 'active', updated_at = now()
                WHERE id = %s::uuid
                """,
                (campaign_id,),
            )


def _delete_followups(campaign_id: str) -> None:
    """Delete both follow-up messages (used when regenerating the sequence)."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                DELETE FROM outreach_messages
                WHERE campaign_id = %s::uuid
                  AND message_type IN ('email_followup_1', 'email_followup_2')
                """,
                (campaign_id,),
            )


def _restore_post_regen_status(campaign_id: str) -> None:
    """After regeneration, return to a review state: keep 'active' if the cold
    email already went out, otherwise back to 'pending_approval'."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT 1 FROM outreach_messages
                WHERE campaign_id = %s::uuid AND message_type = 'cold_email'
                  AND send_status = 'sent' LIMIT 1
                """,
                (campaign_id,),
            )
            new_status = "active" if cur.fetchone() else "pending_approval"
            cur.execute(
                "UPDATE outreach_campaigns SET status = %s, updated_at = now() WHERE id = %s::uuid;",
                (new_status, campaign_id),
            )


def _set_campaign_escalated(campaign_id: str, reason: str) -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE outreach_campaigns
                SET status = 'escalated', escalation_reason = %s, updated_at = now()
                WHERE id = %s::uuid
                """,
                (reason, campaign_id),
            )


def _delete_message(message_id: str) -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM outreach_messages WHERE id = %s::uuid;",
                (message_id,),
            )


# ---------------------------------------------------------------------------
# Regeneration background task
# ---------------------------------------------------------------------------

async def _run_regeneration(
    campaign_id: str,
    message_type: str,
    old_message_id: str,
) -> None:
    """Re-generate a message and replace the old one, then re-score.

    cold_email regenerates just the cold email; a follow-up regenerates the whole
    2-email sequence (they share context and must stay mutually distinct).
    """
    from employees.sdr_002.stages.stage_01_validate import validate_bdr
    from employees.sdr_002.stages.stage_02_extract import extract_context
    from employees.sdr_002.stages.stage_04_email import generate_cold_email
    from employees.sdr_002.stages.stage_06_sequence import generate_sequence
    from employees.sdr_002.stages.stage_09_score import score_and_finalise

    config = load_config()
    campaign_uuid = uuid.UUID(campaign_id)

    try:
        campaign = await asyncio.to_thread(_fetch_campaign_for_regen, campaign_id)
        if not campaign:
            log.error("Regeneration: campaign not found", extra={"campaign_id": campaign_id})
            return

        bdr_report_id = uuid.UUID(str(campaign["bdr_report_id"]))
        campaign_settings = campaign["campaign_settings"] or {}

        bdr_data = await asyncio.to_thread(validate_bdr, bdr_report_id, config)
        ctx = await asyncio.to_thread(extract_context, bdr_data, campaign_settings, config)

        if message_type == "cold_email":
            await asyncio.to_thread(_delete_message, old_message_id)
            await asyncio.to_thread(generate_cold_email, campaign_uuid, ctx, config)
        elif message_type in ("email_followup_1", "email_followup_2"):
            # Regenerate both follow-ups together (shared context + distinctness rule)
            await asyncio.to_thread(_delete_followups, campaign_id)
            await asyncio.to_thread(generate_sequence, campaign_uuid, ctx, config)
        else:
            log.warning(
                "Regeneration: unsupported message_type — skipping",
                extra={"campaign_id": campaign_id, "message_type": message_type},
            )
            return

        # Recompute confidence score after replacement
        await asyncio.to_thread(score_and_finalise, campaign_uuid, ctx, config)

        # Return to a review state so the new content can be approved
        await asyncio.to_thread(_restore_post_regen_status, campaign_id)

        log.info(
            "Regeneration complete",
            extra={"campaign_id": campaign_id, "message_type": message_type},
        )

    except Exception as exc:
        log.error(
            "Regeneration failed",
            extra={"campaign_id": campaign_id, "error": str(exc)},
        )
        await asyncio.to_thread(
            _set_campaign_escalated, campaign_id, f"Regeneration failed: {exc}"
        )


# ---------------------------------------------------------------------------
# Approval action handler (shared logic for all four endpoints)
# ---------------------------------------------------------------------------

async def _handle_approval(
    campaign_id: str,
    message_id: str,
    body: ApprovalRequest,
    current_user: dict,
    background_tasks: BackgroundTasks,
) -> dict:
    config = load_config()
    user_id = str(current_user["id"])

    # Guard: campaign must be in pending_approval
    campaign_status = await asyncio.to_thread(_fetch_campaign_status, campaign_id)
    if campaign_status is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    # Allow actions while awaiting approval AND after the cold email is sent
    # (status='active') so remaining follow-ups can still be approved/regenerated.
    if campaign_status not in ("pending_approval", "active"):
        return error_response(
            f"Campaign cannot be modified in its current state (current: {campaign_status}).",
            status.HTTP_409_CONFLICT,
        )

    # Fetch and validate message belongs to this campaign
    message = await asyncio.to_thread(_fetch_message, message_id)
    if not message or str(message["campaign_id"]) != campaign_id:
        raise HTTPException(status_code=404, detail="Message not found in this campaign.")

    decision = body.decision

    # Validate edited_content is provided for edited decisions
    if decision == "edited" and not body.edited_content:
        return error_response(
            "edited_content is required when decision = edited.",
            status.HTTP_400_BAD_REQUEST,
        )

    # Handle regenerate separately — no approval_decision row created
    if decision == "regenerated":
        current_attempts = message.get("generation_attempts", 1)
        if current_attempts >= config.sdr_max_regeneration_attempts:
            await asyncio.to_thread(
                _set_campaign_escalated,
                campaign_id,
                f"max_regeneration_attempts_reached for message_type {message['message_type']}",
            )
            return wrap_response(
                {
                    "campaign_id": campaign_id,
                    "status": "escalated",
                    "reason": "max_regeneration_attempts_reached",
                }
            )

        # Spawn regeneration background task
        message_type = message["message_type"]
        background_tasks.add_task(
            _run_regeneration, campaign_id, message_type, message_id
        )

        log.info(
            "Regeneration queued",
            extra={"campaign_id": campaign_id, "message_type": message_type},
        )
        return wrap_response({"campaign_id": campaign_id, "status": "regenerating"})

    # All other decisions: create approval_decision + update message
    approval_status_map = {
        "approved": "approved",
        "edited": "edited",
        "rejected": "rejected",
    }
    new_approval_status = approval_status_map.get(decision, decision)

    def _apply():
        with get_connection() as conn:
            _create_approval_decision(
                conn,
                message_id,
                decision,
                user_id,
                body.edited_content,
                body.notes,
            )
            _update_message_approval(
                conn,
                message_id,
                new_approval_status,
                new_content=body.edited_content if decision == "edited" else None,
            )

    await asyncio.to_thread(_apply)

    # Per-message send policy:
    #   - Approving/editing the COLD EMAIL sends it immediately (independent of the
    #     follow-ups) and activates the campaign.
    #   - Approving a FOLLOW-UP just marks it ready; the scheduler sends it on
    #     day 3 / day 7 if the prospect hasn't replied.
    if decision in ("approved", "edited"):
        if message["message_type"] == "cold_email":
            await asyncio.to_thread(_set_campaign_active, campaign_id)
            background_tasks.add_task(send_campaign_cold_email, campaign_id)
            return wrap_response({
                "campaign_id": campaign_id,
                "message_id": message_id,
                "decision": decision,
                "status": "active",
                "sent": "cold_email",
            })
        return wrap_response({
            "campaign_id": campaign_id,
            "message_id": message_id,
            "decision": decision,
            "scheduled": True,
        })

    return wrap_response(
        {"campaign_id": campaign_id, "message_id": message_id, "decision": decision}
    )


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post("/campaigns/{campaign_id}/messages/{message_id}/approve")
async def approve_message(
    campaign_id: str,
    message_id: str,
    body: ApprovalRequest = ApprovalRequest(decision="approved"),
    background_tasks: BackgroundTasks = BackgroundTasks(),
    current_user: dict = Depends(get_current_user),
):
    body.decision = "approved"
    return await _handle_approval(campaign_id, message_id, body, current_user, background_tasks)


@router.post("/campaigns/{campaign_id}/messages/{message_id}/edit")
async def edit_message(
    campaign_id: str,
    message_id: str,
    body: ApprovalRequest,
    background_tasks: BackgroundTasks,
    current_user: dict = Depends(get_current_user),
):
    body.decision = "edited"
    return await _handle_approval(campaign_id, message_id, body, current_user, background_tasks)


@router.post("/campaigns/{campaign_id}/messages/{message_id}/reject")
async def reject_message(
    campaign_id: str,
    message_id: str,
    body: ApprovalRequest = ApprovalRequest(decision="rejected"),
    background_tasks: BackgroundTasks = BackgroundTasks(),
    current_user: dict = Depends(get_current_user),
):
    body.decision = "rejected"
    return await _handle_approval(campaign_id, message_id, body, current_user, background_tasks)


@router.post("/campaigns/{campaign_id}/messages/{message_id}/regenerate")
async def regenerate_message(
    campaign_id: str,
    message_id: str,
    body: ApprovalRequest = ApprovalRequest(decision="regenerated"),
    background_tasks: BackgroundTasks = BackgroundTasks(),
    current_user: dict = Depends(get_current_user),
):
    body.decision = "regenerated"
    return await _handle_approval(campaign_id, message_id, body, current_user, background_tasks)
