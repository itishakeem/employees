"""TechNova OS v1 — FastAPI application entry point.

Startup sequence:
  1. Load config and initialise the PostgreSQL connection pool
  2. Register all routers (auth, employees, assignments, companies, reports, memory, analytics, escalations)
  3. Mount the WebSocket progress endpoint
  4. Start the APScheduler weekly summary job

Run with:
    uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
"""
from __future__ import annotations

import asyncio
import json
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.auth.router import router as auth_router
from api.routers.employees import router as employees_router
from api.routers.assignments import router as assignments_router
from api.routers.companies import router as companies_router
from api.routers.reports import router as reports_router
from api.routers.memory import router as memory_router
from api.routers.analytics import router as analytics_router
from api.routers.escalations import router as escalations_router
from api.routers.outreach import router as outreach_router
from api.routers.approvals import router as approvals_router
from api.routers.replies import router as replies_router
from api.websocket.progress import router as ws_router
from api.scheduler.weekly import start_scheduler, stop_scheduler
from api.scheduler.reply_poller import register_reply_poller
from api.scheduler.sequence_sender import register_sequence_sender
from api.runtime.orchestrator import run_discovery, get_event_bus, _mark_running
from src.config import load_config
from src.memory.db import init_pool, get_connection
from src.memory.repositories.icp import ICPRepository
from src.memory.working import WorkingMemory
from src.utils.logging import get_logger

log = get_logger(__name__)


async def _resume_stuck_assignments() -> None:
    """On startup, find in_progress assignments and re-queue the orchestrator.

    If research_plan was persisted (migration 010), it is reloaded directly.
    Otherwise a minimal fallback plan is used — stage 2 will regenerate
    candidates and stage 3's duplicate detector will skip already-qualified
    companies via the PostgreSQL-backed EpisodicMemory.
    """
    def _fetch_stuck():
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, icp_id, target_industry, geographic_region,
                           research_objective, stage, research_plan
                    FROM research_assignments
                    WHERE status = 'in_progress'
                    ORDER BY created_at ASC;
                    """
                )
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, row)) for row in cur.fetchall()]

    try:
        stuck = await asyncio.to_thread(_fetch_stuck)
    except Exception as exc:
        log.error("Resume: failed to query stuck assignments", extra={"error": str(exc)})
        return

    if not stuck:
        log.info("Resume: no stuck assignments found")
        return

    log.info("Resume: re-queuing stuck assignments", extra={"count": len(stuck)})

    for row in stuck:
        assignment_id = str(row["id"])
        raw_plan = row.get("research_plan")

        # Reconstruct research_plan
        if isinstance(raw_plan, dict):
            research_plan = raw_plan
        elif isinstance(raw_plan, str):
            try:
                research_plan = json.loads(raw_plan)
            except Exception:
                research_plan = None
        else:
            research_plan = None

        if not research_plan:
            research_plan = {
                "assignment_understanding": (
                    f"Resuming: {row['target_industry']} in {row['geographic_region']}"
                ),
                "key_research_questions": [],
                "discovery_strategy": (
                    f"{row['target_industry']} companies {row['geographic_region']}"
                ),
                "qualification_focus": "",
                "success_definition": "",
                "risk_flags": ["Resumed after restart — research plan regenerated"],
                "estimated_complexity": "medium",
            }

        def _load_icp(icp_id=row["icp_id"]):
            # Use get_by_id (not get_active) in case the ICP has been superseded
            return ICPRepository().get_by_id(str(icp_id))

        try:
            icp = await asyncio.to_thread(_load_icp)
        except Exception as exc:
            log.error(
                "Resume: could not load ICP — skipping assignment",
                extra={"assignment_id": assignment_id, "error": str(exc)},
            )
            continue

        wm = WorkingMemory()
        wm.write("assignment_id", assignment_id)
        wm.write("icp", icp)
        wm.write("research_plan", research_plan)
        wm.write("current_stage", row.get("stage", "planning"))

        if not _mark_running(assignment_id):
            log.info("Resume: already running", extra={"assignment_id": assignment_id})
            continue
        get_event_bus(assignment_id)
        asyncio.create_task(run_discovery(assignment_id, icp, research_plan, wm))
        log.info(
            "Resume: orchestrator queued",
            extra={"assignment_id": assignment_id, "from_stage": row.get("stage")},
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    """FastAPI lifespan: initialise resources on startup, clean up on shutdown."""
    # Startup
    cfg = load_config()
    init_pool(cfg.postgres_dsn)
    log.info("PostgreSQL connection pool initialised")

    scheduler = start_scheduler()
    register_reply_poller(scheduler)
    register_sequence_sender(scheduler)

    # Re-queue any assignments that were in-progress when the server last stopped
    asyncio.create_task(_resume_stuck_assignments())

    yield

    # Shutdown
    stop_scheduler()
    log.info("TechNova OS v1 API shutdown complete")


app = FastAPI(
    title="TechNova OS v1 API",
    description="REST + WebSocket API for operating BDS-001 and future Digital Employees.",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS — configurable for dashboard origin
_allow_origins_raw = os.environ.get("ALLOW_ORIGINS", "http://localhost:3000")
_allow_origins = [o.strip() for o in _allow_origins_raw.split(",")]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allow_origins,
    allow_credentials=True,  # Required for httpOnly cookie auth
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register all routers
app.include_router(auth_router)
app.include_router(employees_router)
app.include_router(assignments_router)
app.include_router(companies_router)
app.include_router(reports_router)
app.include_router(memory_router)
app.include_router(analytics_router)
app.include_router(escalations_router)
app.include_router(outreach_router)
app.include_router(approvals_router)
app.include_router(replies_router)
app.include_router(ws_router)


@app.get("/health")
def health():
    """Health check endpoint for Docker Compose and load balancers."""
    return {"status": "ok", "service": "technova-os-api", "version": "1.0.0"}
