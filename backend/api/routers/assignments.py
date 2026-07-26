"""Assignment endpoints.

GET  /api/assignments                — paginated list
POST /api/assignments                — create + trigger BDS-001 runtime
GET  /api/assignments/{id}           — detail + stage statuses
"""
from __future__ import annotations

import asyncio
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from pydantic import BaseModel

from api.deps import get_current_user
from api.models.shared import error_response, wrap_response
from api.runtime.orchestrator import run_discovery, get_event_bus
from src.config import load_config
from src.memory.db import get_connection
from src.memory.repositories.assignment import AssignmentRepository
from src.memory.repositories.icp import ICPRepository
from src.memory.working import WorkingMemory
from src.workflows.stage_01_receive import receive_assignment
from src.utils.logging import get_logger

log = get_logger(__name__)
router = APIRouter(prefix="/api/assignments", tags=["assignments"])


class NewAssignmentRequest(BaseModel):
    industry: str
    country: str
    company_size_min: Optional[int] = None
    company_size_max: Optional[int] = None
    company_limit: int = 5
    priority: str = "medium"  # high | medium | low
    notes: Optional[str] = None


def _row_to_dict(row, cols) -> dict:
    return dict(zip(cols, row))


def _fetch_assignments(page: int, limit: int) -> list[dict]:
    offset = (page - 1) * limit
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT id, target_industry, geographic_region, stage, status,
                       assigned_to, sales_manager_id, created_at, completed_at
                FROM research_assignments
                ORDER BY created_at DESC
                LIMIT %s OFFSET %s;
            """, (limit, offset))
            cols = [d[0] for d in cur.description]
            return [_row_to_dict(r, cols) for r in cur.fetchall()]


def _fetch_assignment(assignment_id: str) -> dict | None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM research_assignments WHERE id = %s;", (assignment_id,))
            row = cur.fetchone()
            if not row:
                return None
            cols = [d[0] for d in cur.description]
            return _row_to_dict(row, cols)


def _fetch_stage_statuses(assignment_id: str) -> list[dict]:
    """Build a list of stage status dicts from the assignment's current stage."""
    STAGES = [
        "receive", "discovery", "qualification", "research",
        "decision_makers", "analysis", "bottlenecks",
        "opportunities", "roi", "report",
    ]
    assignment = _fetch_assignment(assignment_id)
    if not assignment:
        return []

    current_stage = assignment.get("stage", "pending")
    stage_order = {s: i for i, s in enumerate(STAGES)}

    if current_stage == "complete":
        # Terminal state reached via the "no qualified companies" short-circuit
        # (assignment.stage is set to the literal 'complete', not a pipeline
        # stage name) — stages 4-10 never ran if no company was qualified.
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT count(*) FROM qualified_companies WHERE assignment_id = %s::uuid;",
                    (assignment_id,),
                )
                has_qualified = cur.fetchone()[0] > 0
        qualification_idx = stage_order["qualification"]
        return [
            {
                "stage_name": stage,
                "status": "complete" if (has_qualified or i <= qualification_idx) else "skipped",
            }
            for i, stage in enumerate(STAGES)
        ]

    current_idx = stage_order.get(current_stage, -1)

    statuses = []
    for i, stage in enumerate(STAGES):
        if i < current_idx:
            s = "complete"
        elif i == current_idx:
            s = "running" if assignment.get("status") == "in_progress" else "complete"
        else:
            s = "waiting"
        statuses.append({"stage_name": stage, "status": s})
    return statuses


@router.get("")
def list_assignments(
    page: int = 1,
    limit: int = 20,
    _user: dict = Depends(get_current_user),
):
    rows = _fetch_assignments(page, limit)
    for r in rows:
        r["id"] = str(r["id"])
    return wrap_response(rows, meta={"page": page, "limit": limit})


@router.post("", status_code=status.HTTP_202_ACCEPTED)
async def create_assignment(
    body: NewAssignmentRequest,
    background_tasks: BackgroundTasks,
    current_user: dict = Depends(get_current_user),
):
    """Create a new Business Discovery assignment and trigger BDS-001."""
    config = load_config()
    icp_repo = ICPRepository()

    # Create an ICP definition from the form fields
    icp = icp_repo.create(
        name=f"{body.industry} — {body.country}",
        target_industries=[body.industry],
        target_regions=[body.country],
        size_range_min=body.company_size_min,
        size_range_max=body.company_size_max,
        created_by=str(current_user["id"]),
    )

    assignment_input = {
        "icp_id": str(icp["id"]),
        "target_industry": body.industry,
        "geographic_region": body.country,
        "company_size_min": body.company_size_min,
        "company_size_max": body.company_size_max,
        "research_objective": (
            f"Discover and analyze up to {body.company_limit} companies in "
            f"{body.industry} in {body.country}. "
            f"Priority: {body.priority}."
            + (f" Notes: {body.notes}" if body.notes else "")
        ),
        "sales_manager_id": str(current_user["id"]),
        "historical_context": "",
    }

    # Stage 1 runs synchronously to get assignment_id before returning 202
    working_memory = WorkingMemory()
    try:
        result = receive_assignment(assignment_input, config, working_memory)
    except Exception as exc:
        log.error("Stage 1 failed", extra={"error": str(exc)})
        return error_response(f"Failed to create assignment: {exc}", status.HTTP_500_INTERNAL_SERVER_ERROR)

    assignment_id = result["assignment_id"]
    research_plan = result["research_plan"]
    loaded_icp = working_memory.read("icp") or icp

    # Update digital_employees registry with current assignment
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE digital_employees SET current_assignment_id = %s, current_stage = 'planning' WHERE id = 'bds-001';",
                    (assignment_id,),
                )
    except Exception:
        pass  # Non-fatal

    # Ensure event bus exists before the background task starts
    get_event_bus(assignment_id)

    # Spawn background orchestrator (stages 2–10)
    background_tasks.add_task(
        _run_orchestrator,
        assignment_id, loaded_icp, research_plan, working_memory,
    )

    return wrap_response(
        {"assignment_id": assignment_id, "stage": "planning"},
        meta={"message": "Assignment created — BDS-001 is running."},
    )


async def _run_orchestrator(
    assignment_id: str,
    icp: dict,
    research_plan: dict,
    working_memory: WorkingMemory,
) -> None:
    """Thin async wrapper so BackgroundTasks can schedule the orchestrator."""
    try:
        await run_discovery(assignment_id, icp, research_plan, working_memory)
    except Exception as exc:
        log.error(
            "Orchestrator unhandled error",
            extra={"assignment_id": assignment_id, "error": str(exc)},
        )


@router.get("/{assignment_id}")
def get_assignment(
    assignment_id: str,
    _user: dict = Depends(get_current_user),
):
    assignment = _fetch_assignment(assignment_id)
    if not assignment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assignment not found")

    assignment["id"] = str(assignment["id"])
    if assignment.get("icp_id"):
        assignment["icp_id"] = str(assignment["icp_id"])

    stage_statuses = _fetch_stage_statuses(assignment_id)
    return wrap_response({**assignment, "stages": stage_statuses})
