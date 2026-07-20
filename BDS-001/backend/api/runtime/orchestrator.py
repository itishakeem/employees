"""FastAPI async orchestrator — sequences BDS-001 discovery stages 2–10.

Replaces n8n's workflow orchestration role (ADR-004). Stage modules in
src/workflows/ are called directly as synchronous Python functions via
asyncio.to_thread() so the event loop is never blocked.

Escalation detection: after each stage, the escalation repository is
checked for new unresolved records. When found, an escalated event is
emitted and the orchestrator suspends until the PATCH /escalations/{id}/resolve
endpoint signals resumption via an asyncio.Event.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID

from src.config import load_config
from src.memory.db import get_connection, init_pool
from src.memory.repositories.assignment import AssignmentRepository
from src.memory.repositories.business_profile import BusinessProfileRepository
from src.memory.repositories.bottleneck import BottleneckRepository
from src.memory.repositories.qualified_company import QualifiedCompanyRepository
from src.memory.repositories.escalation import EscalationRepository
from src.memory.working import WorkingMemory
from src.utils.logging import get_logger

# Stage imports
from src.workflows.stage_02_discover import discover_companies
from src.workflows.stage_03_qualify import qualify_companies
from src.workflows.stage_04_research import research_business_profile
from src.workflows.stage_05_decision_makers import identify_decision_makers
from src.workflows.stage_06_analysis import analyse_operations
from src.workflows.stage_07_bottlenecks import identify_bottlenecks
from src.workflows.stage_08_opportunities import analyse_opportunities
from src.workflows.stage_09_roi import estimate_roi
from src.workflows.stage_10_report import compile_report

log = get_logger(__name__)

# ---------------------------------------------------------------------------
# Progress event
# ---------------------------------------------------------------------------

@dataclass
class ProgressEvent:
    assignment_id: str
    stage_name: str
    status: str                      # running | complete | failed | escalated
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

# assignment_id → asyncio.Queue of ProgressEvent
_event_buses: dict[str, asyncio.Queue] = {}

# escalation_id → asyncio.Event (set by PATCH /escalations/{id}/resolve)
_escalation_events: dict[str, asyncio.Event] = {}


def get_event_bus(assignment_id: str) -> asyncio.Queue:
    """Return (or create) the progress event queue for an assignment."""
    if assignment_id not in _event_buses:
        _event_buses[assignment_id] = asyncio.Queue()
    return _event_buses[assignment_id]


def get_escalation_event(escalation_id: str) -> asyncio.Event:
    """Return (or create) the resumption event for an escalation."""
    if escalation_id not in _escalation_events:
        _escalation_events[escalation_id] = asyncio.Event()
    return _escalation_events[escalation_id]


def signal_escalation_resolved(escalation_id: str) -> None:
    """Called by PATCH /escalations/{id}/resolve to resume the orchestrator."""
    ev = _escalation_events.get(escalation_id)
    if ev:
        ev.set()
        log.info("Escalation signal sent", extra={"escalation_id": escalation_id})


# ---------------------------------------------------------------------------
# Escalation helpers
# ---------------------------------------------------------------------------

async def _check_new_escalations(
    assignment_id: str,
    known_ids: set[str],
    event_bus: asyncio.Queue,
    stage_name: str,
    company_name: Optional[str] = None,
) -> set[str]:
    """After a stage runs, check for new unresolved escalations.

    If any are found, emit an escalated progress event and await resolution.
    Returns the updated set of known escalation IDs.
    """
    def _fetch():
        repo = EscalationRepository()
        return repo.get_by_assignment(assignment_id)

    records = await asyncio.to_thread(_fetch)
    new_unresolved = [
        r for r in records
        if str(r["id"]) not in known_ids and not r.get("resolved")
    ]
    for record in new_unresolved:
        esc_id = str(record["id"])
        known_ids.add(esc_id)
        event = get_escalation_event(esc_id)
        await event_bus.put(
            ProgressEvent(
                assignment_id=assignment_id,
                stage_name=stage_name,
                status="escalated",
                escalation_id=esc_id,
                company_name=company_name,
            )
        )
        log.info(
            "Orchestrator paused — escalation detected",
            extra={"assignment_id": assignment_id, "escalation_id": esc_id},
        )
        await event.wait()
        log.info(
            "Orchestrator resumed after escalation resolved",
            extra={"assignment_id": assignment_id, "escalation_id": esc_id},
        )
    return known_ids


async def _advance_stage(assignment_id: str, stage: str) -> None:
    """Update the assignment stage in the database."""
    def _update():
        AssignmentRepository().update_stage(assignment_id, stage)
    await asyncio.to_thread(_update)


# ---------------------------------------------------------------------------
# Per-company stages (4–10)
# ---------------------------------------------------------------------------

async def _run_company_stages(
    assignment_id: str,
    qualified_company: dict,
    config: Any,
    working_memory: WorkingMemory,
    event_bus: asyncio.Queue,
    known_escalation_ids: set[str],
) -> set[str]:
    """Run stages 4–10 for a single qualified company.

    Returns the updated known_escalation_ids set.
    """
    company_name = qualified_company.get("company_name", "")
    company_id = str(qualified_company["id"])

    async def emit(status: str, stage_name: str) -> None:
        await event_bus.put(ProgressEvent(
            assignment_id=assignment_id,
            stage_name=stage_name,
            status=status,
            company_name=company_name,
        ))

    # --- Stage 4: Business Profile Research ---
    await _advance_stage(assignment_id, "research")
    await emit("running", "research")
    try:
        r4 = await asyncio.to_thread(
            research_business_profile,
            assignment_id, qualified_company, config, working_memory,
        )
    except Exception as exc:
        log.error("Stage 4 failed", extra={"assignment_id": assignment_id, "error": str(exc)})
        await emit("failed", "research")
        raise
    await emit("complete", "research")
    known_escalation_ids = await _check_new_escalations(
        assignment_id, known_escalation_ids, event_bus, "research", company_name
    )

    # Fetch business_profile dict for downstream stages
    def _fetch_profile():
        return BusinessProfileRepository().get_by_id(r4["business_profile_id"])
    business_profile = await asyncio.to_thread(_fetch_profile)

    # --- Stage 5: Decision Makers ---
    await _advance_stage(assignment_id, "decision_makers")
    await emit("running", "decision_makers")
    try:
        r5 = await asyncio.to_thread(
            identify_decision_makers,
            assignment_id, qualified_company, config, working_memory,
        )
    except Exception as exc:
        log.error("Stage 5 failed", extra={"assignment_id": assignment_id, "error": str(exc)})
        await emit("failed", "decision_makers")
        raise
    await emit("complete", "decision_makers")
    known_escalation_ids = await _check_new_escalations(
        assignment_id, known_escalation_ids, event_bus, "decision_makers", company_name
    )
    decision_maker_ids = r5.get("decision_maker_ids", [])

    # --- Stage 6: Operational Analysis ---
    await _advance_stage(assignment_id, "analysis")
    await emit("running", "analysis")
    try:
        r6 = await asyncio.to_thread(
            analyse_operations,
            assignment_id, qualified_company, business_profile, config, working_memory,
        )
    except Exception as exc:
        log.error("Stage 6 failed", extra={"assignment_id": assignment_id, "error": str(exc)})
        await emit("failed", "analysis")
        raise
    await emit("complete", "analysis")
    known_escalation_ids = await _check_new_escalations(
        assignment_id, known_escalation_ids, event_bus, "analysis", company_name
    )
    workflow_analysis = r6.get("workflow_analysis", {})

    # --- Stage 7: Bottleneck Identification ---
    await _advance_stage(assignment_id, "bottlenecks")
    await emit("running", "bottlenecks")
    try:
        r7 = await asyncio.to_thread(
            identify_bottlenecks,
            assignment_id, qualified_company, business_profile,
            workflow_analysis, config, working_memory,
        )
    except Exception as exc:
        log.error("Stage 7 failed", extra={"assignment_id": assignment_id, "error": str(exc)})
        await emit("failed", "bottlenecks")
        raise
    await emit("complete", "bottlenecks")
    known_escalation_ids = await _check_new_escalations(
        assignment_id, known_escalation_ids, event_bus, "bottlenecks", company_name
    )
    bottleneck_ids = r7.get("bottleneck_ids", [])

    # Fetch bottleneck dicts for Stage 8
    def _fetch_bottlenecks():
        repo = BottleneckRepository()
        return [repo.get_by_id(bid) for bid in bottleneck_ids]
    bottlenecks = await asyncio.to_thread(_fetch_bottlenecks)

    # --- Stage 8: AI Opportunity Analysis ---
    await _advance_stage(assignment_id, "opportunities")
    await emit("running", "opportunities")
    try:
        r8 = await asyncio.to_thread(
            analyse_opportunities,
            assignment_id, qualified_company, bottlenecks, config, working_memory,
        )
    except Exception as exc:
        log.error("Stage 8 failed", extra={"assignment_id": assignment_id, "error": str(exc)})
        await emit("failed", "opportunities")
        raise
    await emit("complete", "opportunities")
    known_escalation_ids = await _check_new_escalations(
        assignment_id, known_escalation_ids, event_bus, "opportunities", company_name
    )
    opportunity_ids = r8.get("opportunity_ids", [])
    no_opportunity_rationale = r8.get("not_applicable_rationale")

    # --- Stage 9: ROI Estimation ---
    await _advance_stage(assignment_id, "roi")
    await emit("running", "roi")
    try:
        r9 = await asyncio.to_thread(
            estimate_roi,
            assignment_id, qualified_company, opportunity_ids, config, working_memory,
        )
    except Exception as exc:
        log.error("Stage 9 failed", extra={"assignment_id": assignment_id, "error": str(exc)})
        await emit("failed", "roi")
        raise
    await emit("complete", "roi")
    known_escalation_ids = await _check_new_escalations(
        assignment_id, known_escalation_ids, event_bus, "roi", company_name
    )
    roi_estimate_ids = r9.get("roi_estimate_ids", [])

    # --- Stage 10: Report Compilation ---
    await _advance_stage(assignment_id, "reporting")
    await emit("running", "report")

    # Build summary texts from working memory context
    executive_summary = working_memory.read("executive_summary") or (
        f"Business discovery analysis for {company_name} is complete. "
        f"Identified {len(bottleneck_ids)} bottleneck(s) and "
        f"{len(opportunity_ids)} Digital Employee opportunity(s)."
    )
    outreach_insights = working_memory.read("personalized_outreach_insights") or (
        f"Key opportunities at {company_name}: {', '.join(str(b) for b in bottlenecks[:2]) if bottlenecks else 'See full report'}."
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
        log.error("Stage 10 failed", extra={"assignment_id": assignment_id, "error": str(exc)})
        await emit("failed", "report")
        raise
    await emit("complete", "report")

    # Update digital_employees.reports_generated counter
    def _update_de():
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE digital_employees SET reports_generated = reports_generated + 1 WHERE id = 'bds-001';"
                )
    await asyncio.to_thread(_update_de)

    log.info(
        "Company discovery complete",
        extra={
            "assignment_id": assignment_id,
            "company": company_name,
            "report_id": r10.get("report_id"),
            "completion_status": r10.get("completion_status"),
        },
    )
    return known_escalation_ids


# ---------------------------------------------------------------------------
# Main orchestrator entry point
# ---------------------------------------------------------------------------

async def run_discovery(
    assignment_id: str,
    icp: dict,
    research_plan: dict,
    working_memory: WorkingMemory,
) -> None:
    """Background task: orchestrate stages 2–10 for a discovery assignment.

    Stage 1 (receive_assignment) is called synchronously by POST /api/assignments
    before this function is spawned, so working_memory already contains icp,
    research_plan, and assignment_id.

    Emits ProgressEvent objects to the assignment's asyncio.Queue, which the
    WebSocket endpoint subscribes to and forwards to the browser.
    """
    config = load_config()
    event_bus = get_event_bus(assignment_id)
    known_escalation_ids: set[str] = set()

    async def emit(status: str, stage_name: str) -> None:
        await event_bus.put(ProgressEvent(
            assignment_id=assignment_id,
            stage_name=stage_name,
            status=status,
        ))

    log.info("Orchestrator started", extra={"assignment_id": assignment_id})

    # --- Stage 2: Company Discovery ---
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
        return
    await emit("complete", "discovery")
    known_escalation_ids = await _check_new_escalations(
        assignment_id, known_escalation_ids, event_bus, "discovery"
    )

    # --- Stage 3: Qualification ---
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
        return
    await emit("complete", "qualification")
    known_escalation_ids = await _check_new_escalations(
        assignment_id, known_escalation_ids, event_bus, "qualification"
    )

    qualified_companies: list[dict] = r3.get("qualified_companies", [])
    if not qualified_companies:
        log.info(
            "No qualified companies — discovery complete with no results",
            extra={"assignment_id": assignment_id},
        )
        # Mark assignment complete with no-results note
        def _close():
            repo = AssignmentRepository()
            repo.update_status(assignment_id, "complete")
        await asyncio.to_thread(_close)
        return

    # --- Stages 4–10 per qualified company ---
    for company in qualified_companies:
        try:
            known_escalation_ids = await _run_company_stages(
                assignment_id, company, config, working_memory, event_bus, known_escalation_ids
            )
        except Exception as exc:
            log.error(
                "Company pipeline failed",
                extra={
                    "assignment_id": assignment_id,
                    "company": company.get("company_name", ""),
                    "error": str(exc),
                },
            )
            # Continue with next company rather than halting the whole assignment

    # --- Mark assignment complete ---
    def _complete():
        repo = AssignmentRepository()
        repo.update_stage(assignment_id, "complete")
        repo.update_status(assignment_id, "complete")
        # Update digital_employees registry with current assignment cleared
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE digital_employees SET current_assignment_id = NULL, current_stage = NULL WHERE id = 'bds-001';"
                )
    await asyncio.to_thread(_complete)

    log.info("Discovery assignment complete", extra={"assignment_id": assignment_id})
    # Sentinel event to close any waiting WebSocket subscribers
    await event_bus.put(ProgressEvent(
        assignment_id=assignment_id,
        stage_name="complete",
        status="complete",
    ))
