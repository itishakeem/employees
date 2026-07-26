"""SDR-002 outreach campaign endpoints.

POST /api/outreach/campaigns        — trigger outreach generation from a BDR
GET  /api/outreach/campaigns        — paginated campaign list
GET  /api/outreach/campaigns/{id}   — campaign detail with messages
"""
from __future__ import annotations

import asyncio
import json
import uuid
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, WebSocket, WebSocketDisconnect, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from api.deps import get_current_user
from api.models.shared import error_response, wrap_response
from employees.sdr_002.runtime.orchestrator import (
    _mark_running,
    get_campaign_bus,
    run_outreach,
)
from src.config import load_config
from src.memory.db import get_connection
from src.utils.logging import get_logger

log = get_logger(__name__)
router = APIRouter(prefix="/api/outreach", tags=["outreach"])


# ---------------------------------------------------------------------------
# Request / Response models
# ---------------------------------------------------------------------------

class CampaignSettings(BaseModel):
    tone: str = "professional"
    meeting_booking_url: str = ""
    confidence_threshold_override: Optional[int] = None
    channels: list[str] = ["email", "linkedin"]
    icp_definition_id: Optional[str] = None
    offer_library_version: Optional[str] = None
    outreach_rules: list[str] = []


class NewCampaignRequest(BaseModel):
    bdr_report_id: str
    decision_maker_override: Optional[str] = None
    campaign_settings: CampaignSettings = CampaignSettings()


# ---------------------------------------------------------------------------
# DB helpers
# ---------------------------------------------------------------------------

def _create_campaign(
    bdr_report_id: str,
    decision_maker_id: str | None,
    company_id: str,
    campaign_settings: dict,
    created_by: str,
) -> str:
    campaign_id = str(uuid.uuid4())
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO outreach_campaigns
                    (id, bdr_report_id, company_id, decision_maker_id,
                     campaign_settings, status, created_by)
                VALUES (%s, %s::uuid, %s::uuid, %s, %s, 'draft', %s::uuid)
                """,
                (
                    campaign_id,
                    bdr_report_id,
                    company_id,
                    decision_maker_id,
                    json.dumps(campaign_settings),
                    created_by,
                ),
            )
    return campaign_id


def _fetch_bdr_company(bdr_report_id: str) -> dict | None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT bdr.qualified_company_id, bdr.decision_maker_profile_ids,
                       bdr.overall_confidence_score
                FROM business_discovery_reports bdr
                WHERE bdr.id = %s::uuid
                """,
                (bdr_report_id,),
            )
            row = cur.fetchone()
            if row is None:
                return None
            cols = [d[0] for d in cur.description]
            return dict(zip(cols, row))


def _find_recent_duplicate(
    bdr_report_id: str,
    decision_maker_id: str | None,
    window_days: int,
) -> str | None:
    from datetime import datetime, timedelta, timezone
    cutoff = datetime.now(tz=timezone.utc) - timedelta(days=window_days)
    with get_connection() as conn:
        with conn.cursor() as cur:
            if decision_maker_id:
                cur.execute(
                    """
                    SELECT id FROM outreach_campaigns
                    WHERE bdr_report_id = %s::uuid
                      AND decision_maker_id = %s::uuid
                      AND created_at >= %s
                    ORDER BY created_at DESC LIMIT 1
                    """,
                    (bdr_report_id, decision_maker_id, cutoff),
                )
            else:
                cur.execute(
                    """
                    SELECT id FROM outreach_campaigns
                    WHERE bdr_report_id = %s::uuid
                      AND decision_maker_id IS NULL
                      AND created_at >= %s
                    ORDER BY created_at DESC LIMIT 1
                    """,
                    (bdr_report_id, cutoff),
                )
            row = cur.fetchone()
            return str(row[0]) if row else None


def _fetch_campaigns(page: int, limit: int) -> list[dict]:
    offset = (page - 1) * limit
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT oc.id, qc.company_name,
                       dp.full_name AS decision_maker_name,
                       oc.status, oc.outreach_confidence_score, oc.created_at
                FROM outreach_campaigns oc
                JOIN qualified_companies qc ON oc.company_id = qc.id
                LEFT JOIN decision_maker_profiles dp ON oc.decision_maker_id = dp.id
                ORDER BY oc.created_at DESC
                LIMIT %s OFFSET %s
                """,
                (limit, offset),
            )
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, row)) for row in cur.fetchall()]


def _fetch_campaign_detail(campaign_id: str) -> dict | None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM outreach_campaigns WHERE id = %s::uuid;",
                (campaign_id,),
            )
            row = cur.fetchone()
            if row is None:
                return None
            cols = [d[0] for d in cur.description]
            campaign = dict(zip(cols, row))

            cur.execute(
                """
                SELECT id, message_type, channel, sequence_position, content,
                       rendered_body, approval_status, send_status, sent_at,
                       outreach_confidence_score, generation_attempts, created_at
                FROM outreach_messages
                WHERE campaign_id = %s::uuid
                ORDER BY sequence_position ASC NULLS FIRST, created_at ASC
                """,
                (campaign_id,),
            )
            msg_cols = [d[0] for d in cur.description]
            campaign["messages"] = [dict(zip(msg_cols, r)) for r in cur.fetchall()]

            cur.execute(
                "SELECT * FROM outreach_sequences WHERE campaign_id = %s::uuid;",
                (campaign_id,),
            )
            seq_row = cur.fetchone()
            if seq_row:
                seq_cols = [d[0] for d in cur.description]
                campaign["sequence"] = dict(zip(seq_cols, seq_row))
            else:
                campaign["sequence"] = None

    return campaign


def _serialize(d: dict) -> dict:
    """Convert UUIDs and datetimes to strings for JSON serialization."""
    out = {}
    for k, v in d.items():
        if isinstance(v, uuid.UUID):
            out[k] = str(v)
        elif hasattr(v, "isoformat"):
            out[k] = v.isoformat()
        elif isinstance(v, list):
            out[k] = [_serialize(i) if isinstance(i, dict) else i for i in v]
        elif isinstance(v, dict):
            out[k] = _serialize(v)
        else:
            out[k] = v
    return out


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post("", status_code=status.HTTP_202_ACCEPTED)
async def create_campaign(
    body: NewCampaignRequest,
    background_tasks: BackgroundTasks,
    current_user: dict = Depends(get_current_user),
):
    """Trigger SDR-002 outreach generation from a Business Discovery Report."""
    config = load_config()

    # Verify BDR exists and get company_id
    bdr_meta = await asyncio.to_thread(_fetch_bdr_company, body.bdr_report_id)
    if bdr_meta is None:
        return error_response(
            f"Business Discovery Report not found: {body.bdr_report_id}",
            status.HTTP_404_NOT_FOUND,
        )

    # Resolve decision maker
    # decision_maker_profile_ids is uuid[] — psycopg2 returns it as a raw
    # PostgreSQL array literal string e.g. '{uuid1,uuid2}' rather than a list.
    decision_maker_id: str | None = body.decision_maker_override
    if decision_maker_id is None:
        raw_dm = bdr_meta.get("decision_maker_profile_ids") or ""
        if isinstance(raw_dm, list):
            dm_ids = [str(x) for x in raw_dm]
        elif isinstance(raw_dm, str) and raw_dm.startswith("{"):
            dm_ids = [x.strip() for x in raw_dm.strip("{}").split(",") if x.strip()]
        else:
            dm_ids = []
        decision_maker_id = dm_ids[0] if dm_ids else None

    company_id = str(bdr_meta["qualified_company_id"])

    # Duplicate detection (90-day window)
    existing_id = await asyncio.to_thread(
        _find_recent_duplicate,
        body.bdr_report_id,
        decision_maker_id,
        config.sdr_duplicate_window_days,
    )
    if existing_id:
        log.warning(
            "SDR: duplicate campaign detected",
            extra={"bdr_report_id": body.bdr_report_id, "prior_campaign_id": existing_id},
        )
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={
                "data": None,
                "error": "duplicate_campaign",
                "meta": {"prior_campaign_id": existing_id},
            },
        )

    campaign_settings = body.campaign_settings.model_dump()
    if not campaign_settings.get("meeting_booking_url"):
        campaign_settings["meeting_booking_url"] = config.sdr_meeting_booking_url

    # Create campaign row (status=draft)
    campaign_id = await asyncio.to_thread(
        _create_campaign,
        body.bdr_report_id,
        decision_maker_id,
        company_id,
        campaign_settings,
        str(current_user["id"]),
    )

    # Spawn orchestrator pipeline
    if not _mark_running(campaign_id):
        return error_response("Campaign pipeline already running.", status.HTTP_409_CONFLICT)

    event_bus = get_campaign_bus(campaign_id)
    background_tasks.add_task(
        run_outreach,
        campaign_id,
        uuid.UUID(body.bdr_report_id),
        campaign_settings,
        event_bus,
    )

    log.info(
        "SDR: campaign created — pipeline queued",
        extra={"campaign_id": campaign_id, "bdr": body.bdr_report_id},
    )
    return wrap_response({"campaign_id": campaign_id})


@router.get("")
async def list_campaigns(
    page: int = 1,
    per_page: int = 20,
    _user: dict = Depends(get_current_user),
):
    """Paginated list of outreach campaigns."""
    rows = await asyncio.to_thread(_fetch_campaigns, page, per_page)
    return wrap_response(
        [_serialize(r) for r in rows],
        meta={"page": page, "per_page": per_page},
    )


def _fetch_crm_record(campaign_id: str) -> dict | None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT cr.*,
                       qc.industry AS company_industry,
                       dp.linkedin_url AS decision_maker_linkedin,
                       dp.public_contact_info AS decision_maker_email,
                       oc.outreach_confidence_score,
                       (
                           SELECT COUNT(*) FROM outreach_messages om
                           WHERE om.campaign_id = cr.campaign_id
                             AND om.approval_status IN ('approved','edited')
                       ) AS approved_messages_count,
                       os.schedule AS follow_up_schedule
                FROM crm_activity_records cr
                JOIN outreach_campaigns oc ON cr.campaign_id = oc.id
                JOIN qualified_companies qc ON oc.company_id = qc.id
                LEFT JOIN decision_maker_profiles dp ON oc.decision_maker_id = dp.id
                LEFT JOIN outreach_sequences os ON cr.campaign_id = os.campaign_id
                WHERE cr.campaign_id = %s::uuid
                """,
                (campaign_id,),
            )
            row = cur.fetchone()
            if row is None:
                return None
            cols = [d[0] for d in cur.description]
            return dict(zip(cols, row))


def _update_crm_record(campaign_id: str, response_status: str | None, meeting_booked: bool | None) -> dict | None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            updates = []
            params = []
            if response_status is not None:
                updates.append("response_status = %s")
                params.append(response_status)
            if meeting_booked is not None:
                updates.append("meeting_booked = %s")
                params.append(meeting_booked)
            if not updates:
                return None
            params.append(campaign_id)
            cur.execute(
                f"UPDATE crm_activity_records SET {', '.join(updates)}, updated_at = now() WHERE campaign_id = %s::uuid;",
                params,
            )
    return _fetch_crm_record(campaign_id)


def _fetch_campaign_sequence(campaign_id: str) -> dict | None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM outreach_sequences WHERE campaign_id = %s::uuid;",
                (campaign_id,),
            )
            row = cur.fetchone()
            if row is None:
                return None
            cols = [d[0] for d in cur.description]
            seq = dict(zip(cols, row))

            cur.execute(
                """
                SELECT id, message_type, channel, sequence_position, content,
                       rendered_body, approval_status, outreach_confidence_score,
                       generation_attempts, created_at
                FROM outreach_messages
                WHERE campaign_id = %s::uuid
                  AND message_type IN ('cold_email','email_followup_1','email_followup_2','email_breakup')
                ORDER BY sequence_position ASC NULLS FIRST, created_at ASC
                """,
                (campaign_id,),
            )
            msg_cols = [d[0] for d in cur.description]
            seq["messages"] = [dict(zip(msg_cols, r)) for r in cur.fetchall()]
    return seq


@router.get("/{campaign_id}/sequence")
async def get_campaign_sequence(
    campaign_id: str,
    _user: dict = Depends(get_current_user),
):
    """Outreach sequence with schedule and all sequence-type messages."""
    try:
        uuid.UUID(campaign_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid campaign_id format.")

    seq = await asyncio.to_thread(_fetch_campaign_sequence, campaign_id)
    if seq is None:
        raise HTTPException(status_code=404, detail="Sequence not found for this campaign.")

    return wrap_response(_serialize(seq))


class CrmUpdateRequest(BaseModel):
    response_status: Optional[str] = None   # replied_positive | replied_negative | no_reply
    meeting_booked: Optional[bool] = None


@router.get("/{campaign_id}/crm")
async def get_campaign_crm(
    campaign_id: str,
    _user: dict = Depends(get_current_user),
):
    """Full CRM activity record for the campaign."""
    try:
        uuid.UUID(campaign_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid campaign_id format.")

    record = await asyncio.to_thread(_fetch_crm_record, campaign_id)
    if record is None:
        raise HTTPException(status_code=404, detail="CRM record not found for this campaign.")

    return wrap_response(_serialize(record))


@router.patch("/{campaign_id}/crm")
async def update_campaign_crm(
    campaign_id: str,
    body: CrmUpdateRequest,
    _user: dict = Depends(get_current_user),
):
    """Update response_status and/or meeting_booked on the CRM record."""
    try:
        uuid.UUID(campaign_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid campaign_id format.")

    if body.response_status is None and body.meeting_booked is None:
        return error_response("Provide at least one field to update.", status.HTTP_400_BAD_REQUEST)

    updated = await asyncio.to_thread(
        _update_crm_record, campaign_id, body.response_status, body.meeting_booked
    )
    if updated is None:
        raise HTTPException(status_code=404, detail="CRM record not found for this campaign.")

    return wrap_response(_serialize(updated))


@router.websocket("/{campaign_id}/progress")
async def campaign_progress(websocket: WebSocket, campaign_id: str):
    """Stream campaign pipeline progress events to the browser."""
    await websocket.accept()
    log.info("Campaign WS connected", extra={"campaign_id": campaign_id})

    import json as _json
    from employees.sdr_002.runtime.orchestrator import get_campaign_bus, CampaignProgressEvent

    event_bus: asyncio.Queue = get_campaign_bus(campaign_id)

    try:
        while True:
            try:
                event: CampaignProgressEvent = await asyncio.wait_for(
                    event_bus.get(), timeout=30.0
                )
                await websocket.send_text(_json.dumps(event.to_dict()))
                if event.status in ("complete", "escalated", "failed") and event.stage_name == "complete":
                    break
            except asyncio.TimeoutError:
                await websocket.send_text(_json.dumps({"type": "ping"}))
    except WebSocketDisconnect:
        log.info("Campaign WS disconnected", extra={"campaign_id": campaign_id})
    except Exception as exc:
        log.error("Campaign WS error", extra={"campaign_id": campaign_id, "error": str(exc)})


@router.get("/{campaign_id}")
async def get_campaign(
    campaign_id: str,
    _user: dict = Depends(get_current_user),
):
    """Full campaign detail including all generated messages and sequence."""
    try:
        uuid.UUID(campaign_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid campaign_id format.")

    campaign = await asyncio.to_thread(_fetch_campaign_detail, campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")

    return wrap_response(_serialize(campaign))


# ---------------------------------------------------------------------------
# Campaign controls: delete, pause, resume
# ---------------------------------------------------------------------------

def _delete_campaign(campaign_id: str) -> bool:
    """Hard-delete a campaign. Related messages, sequence, CRM record and inbound
    replies are removed via ON DELETE CASCADE. Returns False if not found."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM outreach_campaigns WHERE id = %s::uuid;",
                (campaign_id,),
            )
            return cur.rowcount > 0


def _set_campaign_paused(campaign_id: str, paused: bool) -> str | None:
    """Toggle the paused flag. Returns the new status string, or None if not found."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE outreach_campaigns SET paused = %s, updated_at = now() "
                "WHERE id = %s::uuid RETURNING status;",
                (paused, campaign_id),
            )
            row = cur.fetchone()
            return row[0] if row else None


@router.delete("/{campaign_id}")
async def delete_campaign(
    campaign_id: str,
    _user: dict = Depends(get_current_user),
):
    """Permanently delete a campaign and all of its messages/sequence/CRM rows.
    Any pending scheduled follow-ups stop with it."""
    try:
        uuid.UUID(campaign_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid campaign_id format.")

    deleted = await asyncio.to_thread(_delete_campaign, campaign_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Campaign not found.")

    log.info("SDR: campaign deleted", extra={"campaign_id": campaign_id})
    return wrap_response({"campaign_id": campaign_id, "deleted": True})


@router.post("/{campaign_id}/pause")
async def pause_campaign(
    campaign_id: str,
    _user: dict = Depends(get_current_user),
):
    """Pause the campaign — halts automatic follow-up sends until resumed."""
    try:
        uuid.UUID(campaign_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid campaign_id format.")

    new_status = await asyncio.to_thread(_set_campaign_paused, campaign_id, True)
    if new_status is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")

    log.info("SDR: campaign paused", extra={"campaign_id": campaign_id})
    return wrap_response({"campaign_id": campaign_id, "paused": True, "status": new_status})


@router.post("/{campaign_id}/resume")
async def resume_campaign(
    campaign_id: str,
    _user: dict = Depends(get_current_user),
):
    """Resume a paused campaign — re-enables automatic follow-up sends."""
    try:
        uuid.UUID(campaign_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid campaign_id format.")

    new_status = await asyncio.to_thread(_set_campaign_paused, campaign_id, False)
    if new_status is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")

    log.info("SDR: campaign resumed", extra={"campaign_id": campaign_id})
    return wrap_response({"campaign_id": campaign_id, "paused": False, "status": new_status})
