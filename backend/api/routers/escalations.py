"""Escalations endpoints.

GET   /api/escalations            — list open escalations
PATCH /api/escalations/{id}/resolve — resolve an escalation and resume orchestrator
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from api.deps import get_current_user
from api.models.shared import wrap_response
from api.runtime.orchestrator import signal_escalation_resolved
from src.tools.escalation_manager import process_response
from src.utils.logging import get_logger

log = get_logger(__name__)
router = APIRouter(prefix="/api/escalations", tags=["escalations"])


class ResolveRequest(BaseModel):
    action: str        # confirm | override | provide_information | close
    resolution: str
    override_data: Optional[dict] = None


@router.get("")
def list_escalations(_user: dict = Depends(get_current_user)):
    """Return all open (unresolved) escalations."""
    from src.memory.db import get_connection
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT * FROM escalations
                WHERE resolved = FALSE
                ORDER BY notified_at DESC;
            """)
            cols = [d[0] for d in cur.description]
            rows = []
            for r in cur.fetchall():
                d = dict(zip(cols, r))
                d["id"] = str(d["id"])
                d["assignment_id"] = str(d["assignment_id"])
                rows.append(d)
    return wrap_response(rows)


@router.patch("/{escalation_id}/resolve")
def resolve_escalation(
    escalation_id: str,
    body: ResolveRequest,
    _user: dict = Depends(get_current_user),
):
    """Resolve an escalation and signal the orchestrator to resume."""
    try:
        instruction = process_response(
            escalation_id=escalation_id,
            action=body.action,
            resolution=body.resolution,
            override_data=body.override_data,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    # Signal the waiting orchestrator asyncio.Event to resume
    signal_escalation_resolved(escalation_id)

    return wrap_response({
        "escalation_id": escalation_id,
        "action": instruction.action,
        "should_resume": instruction.should_resume,
        "assignment_id": instruction.assignment_id,
    })
