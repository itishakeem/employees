"""FastAPI async orchestrator — slim 6-stage BDS-001 pipeline.

Consolidated pipeline (was 10 LLM calls, now 3 + 3×N for N companies):
  Stage 1  receive      — no LLM (deterministic template)
  Stage 2  discover     — 1 LLM call (reduced context)
  Stage 3  qualify      — 1 LLM call (batched all candidates)
  Stage 4  research+DM  — 1 LLM call per company (merged stages 4+5)
  Stage 5  analysis+Bns — 1 LLM call per company (merged stages 6+7)
  Stage 6  opps+ROI     — 1 LLM call per company (merged stages 8+9)
  Stage 7  report       — 0 LLM calls (pure DB assembly)

Company stages (4–7) run in PARALLEL via asyncio.gather for fastest wall-clock time.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

from src.config import load_config
from src.memory.db import get_connection
from src.memory.repositories.business_profile import BusinessProfileRepository
from src.memory.repositories.escalation import EscalationRepository
from src.memory.working import WorkingMemory
from src.utils.logging import get_logger

# Stage imports — consolidated set
from src.workflows.stage_02_discover import discover_companies
from src.workflows.stage_03_qualify import qualify_companies
from src.workflows.stage_04_research import research_and_identify          # merged 4+5
from src.workflows.stage_06_analysis import analyse_and_identify_bottlenecks  # merged 6+7
from src.workflows.stage_08_opportunities import analyse_opportunities_and_roi  # merged 8+9
from src.workflows.stage_10_report import compile_report

log = get_logger(__name__)

# ---------------------------------------------------------------------------
# Running-assignment guard — prevents duplicate orchestrators on server reload
# ---------------------------------------------------------------------------

_running_assignments: set[str] = set()


def _mark_running(assignment_id: str) -> bool:
    if assignment_id in _running_assignments:
        return False
    _running_assignments.add(assignment_id)
    return True


def _mark_done(assignment_id: str) -> None:
    _running_assignments.discard(assignment_id)


# ---------------------------------------------------------------------------
# Progress event
# ---------------------------------------------------------------------------

@dataclass
class ProgressEvent:
    assignment_id: str
    stage_name: str
    status: str                      # running | complete | failed | escalated | skipped
    escalation_id: Optional[str] = None
    company_name: Optional[str] = None
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> dict:
        return {
            "assignment_id": self.assignment_id,
            "stage_name": self.stage_name,
            "status": self.status,
            "escalation_id": self.escalation_id,
            "company_name": self.company_name,
            "timestamp": self.timestamp,
        }


# ---------------------------------------------------------------------------
# Global registries
# ---------------------------------------------------------------------------

_event_buses: dict[str, asyncio.Queue] = {}
_escalation_events: dict[str, asyncio.Event] = {}


def get_event_bus(assignment_id: str) -> asyncio.Queue:
    if assignment_id not in _event_buses:
        _event_buses[assignment_id] = asyncio.Queue()
    return _event_buses[assignment_id]


def get_escalation_event(escalation_id: str) -> asyncio.Event:
    if escalation_id not in _escalation_events:
        _escalation_events[escalation_id] = asyncio.Event()
    return _escalation_events[escalation_id]


def signal_escalation_resolved(escalation_id: str) -> None:
    ev = _escalation_events.get(escalation_id)
    if ev:
        ev.set()
        log.info("Escalation signal sent", extra={"escalation_id": escalation_id})


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _advance_stage(assignment_id: str, stage: str) -> None:
    """Direct SQL stage update — bypasses the strict state-machine validator
    so multi-company parallel runs don't collide on transition guards."""
    def _update():
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE research_assignments SET stage = %s WHERE id = %s;",
                    (stage, assignment_id),
                )
    await asyncio.to_thread(_update)


async def _check_escalations(
    assignment_id: str,
    known_ids: set[str],
    event_bus: asyncio.Queue,
    stage_name: str,
    company_name: Optional[str] = None,
) -> set[str]:
    """Check for new unresolved escalations after a stage completes."""
    def _fetch():
        return EscalationRepository().get_by_assignment(assignment_id)

    records = await asyncio.to_thread(_fetch)
    new_unresolved = [
        r for r in records
        if str(r["id"]) not in known_ids and r.get("resolved_at") is None
    ]
    for record in new_unresolved:
        esc_id = str(record["id"])
        known_ids.add(esc_id)
        event = get_escalation_event(esc_id)
        await event_bus.put(ProgressEvent(
            assignment_id=assignment_id, stage_name=stage_name,
            status="escalated", escalation_id=esc_id, company_name=company_name,
        ))
        log.info("Orchestrator paused — escalation", extra={"assignment_id": assignment_id, "esc": esc_id})
        await event.wait()
        log.info("Orchestrator resumed", extra={"assignment_id": assignment_id, "esc": esc_id})
    return known_ids


# ---------------------------------------------------------------------------
# Per-company pipeline (stages 4–7, merged)
# ---------------------------------------------------------------------------

async def _run_company_pipeline(
    assignment_id: str,
    qualified_company: dict,
    config: Any,
    event_bus: asyncio.Queue,
) -> None:
    """Run the merged 4-stage company pipeline for ONE company.

    Each company gets its own WorkingMemory so parallel runs don't collide.
    """
    company_name = qualified_company.get("company_name", "")
    company_id = str(qualified_company["id"])
    wm = WorkingMemory()   # isolated per-company memory
    wm.write("assignment_id", assignment_id)

    async def emit(status: str, stage_name: str) -> None:
        await event_bus.put(ProgressEvent(
            assignment_id=assignment_id,
            stage_name=stage_name,
            status=status,
            company_name=company_name,
        ))

    # --- Stage 4: Research + Decision Makers (merged) ---
    await _advance_stage(assignment_id, "research")
    await emit("running", "research")
    try:
        r4 = await asyncio.to_thread(
            research_and_identify,
            assignment_id, qualified_company, config, wm,
        )
    except Exception as exc:
        log.error("Stage 4 failed", extra={"assignment_id": assignment_id, "company": company_name, "error": str(exc)})
        await emit("failed", "research")
        return
    await emit("complete", "research")
    await emit("running", "decision_makers")    # merged with research — same LLM call, shown as its own step
    await emit("complete", "decision_makers")

    business_profile_id = r4.get("business_profile_id", "")
    decision_maker_ids = r4.get("decision_maker_ids", [])

    # Fetch profile for downstream (normalised, JSON-safe dict)
    def _fetch_profile():
        return BusinessProfileRepository().get_by_id(business_profile_id)

    try:
        business_profile = await asyncio.to_thread(_fetch_profile)
    except Exception as exc:
        log.error("Profile fetch failed", extra={"assignment_id": assignment_id, "bid": business_profile_id, "error": str(exc)})
        # Build minimal placeholder so downstream stages can still run
        business_profile = {
            "id": business_profile_id,
            "products_services": [],
            "revenue_model": "",
            "customer_segments": [],
            "company_size_estimate": "",
            "growth_stage": "mature",
            "sources": [],
            "confidence_score": 0.0,
            "information_age_flag": False,
        }

    # --- Stage 5 (was 6+7): Analysis + Bottlenecks (merged) ---
    await _advance_stage(assignment_id, "analysis")
    await emit("running", "analysis")
    try:
        r6 = await asyncio.to_thread(
            analyse_and_identify_bottlenecks,
            assignment_id, qualified_company, business_profile, config, wm,
        )
    except Exception as exc:
        log.error("Stage 6 failed", extra={"assignment_id": assignment_id, "company": company_name, "error": str(exc)})
        await emit("failed", "analysis")
        return
    await emit("complete", "analysis")
    await emit("running", "bottlenecks")    # merged with analysis — same LLM call, shown as its own step
    await emit("complete", "bottlenecks")

    bottleneck_ids = r6.get("bottleneck_ids", [])
    workflow_analysis = r6.get("workflow_analysis", {})

    # --- Stage 6 (was 8+9): Opportunities + ROI (merged) ---
    await _advance_stage(assignment_id, "opportunities")
    await emit("running", "opportunities")
    try:
        r8 = await asyncio.to_thread(
            analyse_opportunities_and_roi,
            assignment_id, qualified_company, bottleneck_ids, business_profile, config, wm,
        )
    except Exception as exc:
        log.error("Stage 8 failed", extra={"assignment_id": assignment_id, "company": company_name, "error": str(exc)})
        await emit("failed", "opportunities")
        return
    await emit("complete", "opportunities")
    await emit("running", "roi")    # merged with opportunities — same LLM call, shown as its own step
    await emit("complete", "roi")

    opportunity_ids = r8.get("opportunity_ids", [])
    roi_estimate_ids = r8.get("roi_estimate_ids", [])
    no_opportunity_rationale = r8.get("not_applicable_rationale")

    # --- Stage 7 (was 10): Report Compilation — zero LLM calls ---
    await _advance_stage(assignment_id, "reporting")
    await emit("running", "report")

    executive_summary = (
        f"Business discovery for {company_name} complete. "
        f"Found {len(bottleneck_ids)} bottleneck(s) and "
        f"{len(opportunity_ids)} AI opportunity(s)."
    )
    outreach_insights = (
        f"Recommended TechNova Digital Employees can address key bottlenecks at {company_name}. "
        "See full report for ROI estimates and decision-maker contacts."
    )

    try:
        r10 = await asyncio.to_thread(
            compile_report,
            assignment_id,
            company_id,
            qualified_company,
            business_profile,
            decision_maker_ids,
            bottleneck_ids,
            opportunity_ids,
            roi_estimate_ids,
            executive_summary,
            outreach_insights,
            workflow_analysis,
            no_opportunity_rationale,
        )
    except Exception as exc:
        log.error("Report failed", extra={"assignment_id": assignment_id, "company": company_name, "error": str(exc)})
        await emit("failed", "report")
        return

    await emit("complete", "report")

    log.info("Company pipeline complete", extra={
        "assignment_id": assignment_id,
        "company": company_name,
        "report_id": r10.get("report_id"),
        "completion_status": r10.get("completion_status"),
    })


# ---------------------------------------------------------------------------
# Main orchestrator entry point
# ---------------------------------------------------------------------------

async def run_discovery(
    assignment_id: str,
    icp: dict,
    research_plan: dict,
    working_memory: WorkingMemory,
) -> None:
    """Background task: orchestrate the slim 6-stage BDS-001 pipeline.

    Stage 1 (receive) was already run synchronously by POST /api/assignments.
    Company stages (4–7) run in parallel via asyncio.gather.
    """
    if not _mark_running(assignment_id):
        log.info("Orchestrator already running — skipping duplicate", extra={"assignment_id": assignment_id})
        return

    config = load_config()
    event_bus = get_event_bus(assignment_id)

    async def emit(status: str, stage_name: str) -> None:
        await event_bus.put(ProgressEvent(assignment_id=assignment_id, stage_name=stage_name, status=status))

    def _fail_db() -> None:
        try:
            with get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "UPDATE research_assignments SET status='rework_required' WHERE id=%s;",
                        (assignment_id,),
                    )
        except Exception:
            pass

    log.info("Orchestrator started", extra={"assignment_id": assignment_id})

    try:
        # ── Stage 2: Company Discovery ──────────────────────────────────────
        await _advance_stage(assignment_id, "discovery")
        await emit("running", "discovery")
        try:
            r2 = await asyncio.to_thread(
                discover_companies,
                assignment_id, icp, research_plan, config, working_memory,
            )
        except Exception as exc:
            log.error("Stage 2 failed", extra={"assignment_id": assignment_id, "error": str(exc)})
            await emit("failed", "discovery")
            await asyncio.to_thread(_fail_db)
            return
        await emit("complete", "discovery")
        await _check_escalations(assignment_id, set(), event_bus, "discovery")

        # ── Stage 3: Qualification (batched) ────────────────────────────────
        await _advance_stage(assignment_id, "qualification")
        await emit("running", "qualification")
        try:
            r3 = await asyncio.to_thread(
                qualify_companies,
                assignment_id, icp, config, working_memory,
            )
        except Exception as exc:
            log.error("Stage 3 failed", extra={"assignment_id": assignment_id, "error": str(exc)})
            await emit("failed", "qualification")
            await asyncio.to_thread(_fail_db)
            return
        await emit("complete", "qualification")

        qualified_companies: list[dict] = r3.get("qualified_companies", [])
        if not qualified_companies:
            log.info("No qualified companies", extra={"assignment_id": assignment_id})
            def _close():
                with get_connection() as conn:
                    with conn.cursor() as cur:
                        cur.execute(
                            "UPDATE research_assignments SET status='complete', stage='complete', completed_at=NOW() WHERE id=%s;",
                            (assignment_id,),
                        )
                        cur.execute(
                            "UPDATE digital_employees SET current_assignment_id=NULL, current_stage=NULL WHERE id='bds-001';"
                        )
            await asyncio.to_thread(_close)
            for stage_name in (
                "research", "decision_makers", "analysis",
                "bottlenecks", "opportunities", "roi", "report",
            ):
                await emit("skipped", stage_name)
            await event_bus.put(ProgressEvent(assignment_id=assignment_id, stage_name="complete", status="complete"))
            return

        # ── Stages 4–7 per company — run ALL companies in PARALLEL ─────────
        log.info("Running company pipelines in parallel", extra={
            "assignment_id": assignment_id, "company_count": len(qualified_companies),
        })
        tasks = [
            _run_company_pipeline(assignment_id, company, config, event_bus)
            for company in qualified_companies
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                log.error("Company pipeline raised", extra={
                    "assignment_id": assignment_id,
                    "company": qualified_companies[i].get("company_name", ""),
                    "error": str(result),
                })

        # ── Mark assignment complete ─────────────────────────────────────────
        def _complete():
            with get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "UPDATE research_assignments SET stage='complete', status='complete', completed_at=NOW() WHERE id=%s;",
                        (assignment_id,),
                    )
                    cur.execute(
                        "UPDATE digital_employees SET current_assignment_id=NULL, current_stage=NULL, "
                        "reports_generated=reports_generated+%s WHERE id='bds-001';",
                        (len(qualified_companies),),
                    )
        await asyncio.to_thread(_complete)
        log.info("Discovery assignment complete", extra={"assignment_id": assignment_id})

    finally:
        _mark_done(assignment_id)
        await event_bus.put(ProgressEvent(
            assignment_id=assignment_id,
            stage_name="complete",
            status="complete",
        ))
