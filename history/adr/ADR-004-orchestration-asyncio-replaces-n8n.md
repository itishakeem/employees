# ADR-004: Discovery Workflow Orchestration — asyncio Replaces n8n

- **Status:** Accepted
- **Date:** 2026-07-19
- **Feature:** BDS-001 — Business Discovery Specialist / TechNova OS v1
- **Supersedes:** ADR-003 (AI Agent Technology Stack) — orchestration component only.
  Reasoning engine (Claude) and web research (Tavily) decisions from ADR-003 remain in force.
- **Context:** The original architecture (ADR-003) used n8n as the 10-stage workflow
  orchestrator. n8n called Python stage modules via HTTP Request nodes, handled conditional
  branching (escalate vs. proceed), paused workflows on human escalation, and triggered the
  weekly summary via a cron node. TechNova OS v1 adds a FastAPI backend layer that makes
  n8n's orchestration role redundant: the FastAPI backend must already spawn and manage the
  10-stage discovery process to serve the dashboard's real-time progress API. Running both
  FastAPI and n8n as orchestrators would create conflicting controllers and complicate
  escalation pause/resume. The architecture team evaluated whether to keep n8n alongside
  FastAPI or replace it entirely with a Python-native orchestrator.

## Decision

n8n is removed from the active runtime. Its orchestration role is replaced by a
**Python asyncio background task cluster**:

- **Orchestrator**: `api/runtime/orchestrator.py` — an `async def run_discovery()` function
  spawned as an asyncio background task on `POST /api/assignments`. It sequences all 10
  discovery stages in order by importing and calling the existing `stage_0X_*.py` module
  functions directly (no HTTP between orchestrator and runtime).

- **Event bus**: `asyncio.Queue` (one per assignment, registered in a global dict) — the
  orchestrator enqueues `AssignmentProgressEvent` objects after each stage transition;
  the WebSocket endpoint dequeues and pushes them to the browser.

- **Escalation pause**: `asyncio.Event` (one per escalation record) — the orchestrator
  `await`s the event after enqueuing an escalated status; `PATCH /api/escalations/{id}/resolve`
  calls `event.set()` to resume the background task.

- **Weekly summary scheduler**: `api/scheduler/weekly.py` using APScheduler
  `AsyncIOScheduler` — registered on FastAPI startup; fires every Friday at 17:00 UTC,
  replacing n8n's cron trigger node.

- **n8n preserved**: The n8n Data Store is **not removed**. It continues to serve the
  episodic memory layer (`src/memory/episodic.py`) for past discovery records and duplicate
  detection. `n8n_client.py` remains in `src/tools/`. Only the workflow orchestration role
  of n8n is removed.

- **Config impact**: `N8N_HOST` changes from `_require()` to `_optional()` in `src/config.py`.
  The system starts without a running n8n service. The n8n Data Store URL remains optional
  and used only by the episodic memory layer when configured.

- **n8n JSON assets preserved**: `src/workflows/main-discovery.json`,
  `weekly-summary.json`, and `escalation.json` are kept in the repository as documentation
  and future integration reference. They are not loaded at runtime.

## Consequences

### Positive

- **Deployment simplification**: n8n is no longer a required Docker Compose service.
  The full stack reduces from 3 required services (PostgreSQL + n8n + Python) to 2 required
  (PostgreSQL + FastAPI). `N8N_HOST` is no longer a deployment blocker.
- **Eliminates the polyglot penalty**: Engineers work in Python + TypeScript only. The
  n8n workflow JSON format (not diff-friendly in Git, requires n8n UI to edit) is no
  longer the source of truth for the discovery SOP.
- **Direct function calls are faster and more observable**: Stage transitions are Python
  function calls with Python stack traces, not HTTP round-trips. Debugging a failed stage
  requires no n8n UI; a standard Python debugger or log line is sufficient.
- **Unit testing is straightforward**: Each stage module can be imported and tested as a
  pure function. No need to mock HTTP calls or n8n node behaviors.
- **WebSocket integration is native**: The asyncio event bus connects the orchestrator
  directly to the WebSocket endpoint without any external notification system.
- **No loss of stage logic**: All 10 stage Python modules (`stage_01_receive.py` through
  `stage_10_report.py`) are unchanged. The orchestrator calls them; it does not replace them.

### Negative

- **Loss of visual workflow inspector**: The 10-stage SOP is no longer visible in n8n's
  UI. Non-engineers (Sales Manager, Founder) can no longer inspect or trace the workflow
  without reading Python code. The stage sequence is now only documented in code and
  `tasks.md`.
- **In-process execution means shared fate with the API process**: If the FastAPI server
  crashes mid-discovery, the in-flight background task is lost. n8n, being a separate
  process, would survive a Python runtime crash. Mitigation: the assignment stage is
  persisted to PostgreSQL after each stage completes; on restart the orchestrator can
  detect incomplete assignments and offer manual re-trigger.
- **asyncio.Event-based escalation pause requires careful implementation**: n8n's native
  pause/resume was battle-tested. The custom asyncio.Event approach must correctly handle
  timeout, cancellation, and concurrent escalations within a single assignment.
- **n8n Data Store dependency remains**: Because episodic memory still uses the n8n Data
  Store, n8n cannot be fully removed from the infrastructure. Operators still need either
  an n8n instance or a migration of episodic data to PostgreSQL (flagged as a v1.1 decision).
- **APScheduler is a new dependency**: APScheduler introduces its own lifecycle (start on
  FastAPI startup, stop on shutdown) and potential for missed jobs on server restart. A job
  persistence backend (SQLAlchemy job store) is recommended for production to survive restarts.

## Alternatives Considered

**Alternative A — Keep n8n as orchestrator alongside FastAPI**
Run n8n as before; FastAPI exposes the REST API and calls n8n's webhook to start a
discovery; n8n calls Python stage HTTP endpoints as before.

Why rejected: Creates two orchestrators. FastAPI would need to proxy assignment creation
to n8n and translate n8n webhook callbacks back into WebSocket events. The escalation
path becomes a three-party handshake (dashboard → FastAPI → n8n → FastAPI → dashboard).
WebSocket progress events would require n8n to call a FastAPI notification endpoint after
each stage, adding complexity and latency. The operational benefit of removing n8n (simpler
deployment) is lost entirely.

**Alternative B — Celery + Redis as background worker**
Replace n8n with Celery workers processing discovery tasks from a Redis queue.

Why rejected: Adds two new required infrastructure components (Celery worker process +
Redis message broker) for a use case that today runs at the scale of one assignment at a
time. Over-engineered for v1.0. Celery's distributed execution model is valuable when tasks
need to scale horizontally; BDS-001 is I/O-bound on Claude and Tavily API calls, not CPU-bound,
so local asyncio concurrency is sufficient. Flagged as a v2 option when horizontal scaling
of concurrent assignments is needed.

**Alternative C — FastAPI `BackgroundTasks` (simple) instead of asyncio Queue**
Use FastAPI's built-in `BackgroundTasks` (fires-and-forgets a function after the HTTP response).

Why rejected: FastAPI `BackgroundTasks` does not support inter-task communication. The
WebSocket progress endpoint needs to receive events from the running background task in
real time. `asyncio.Queue` as an event bus provides this communication channel cleanly.
`BackgroundTasks` would require a shared global mutable state dict (fragile) or polling
(adds latency to progress updates).

**Alternative D — Temporal or Prefect workflow engine**
Adopt a dedicated workflow orchestration platform (Temporal, Prefect, or Dagster) that
provides durable execution, workflow history, and visual inspection.

Why rejected: Temporal and Prefect are enterprise-scale solutions that introduce their own
server processes, persistence layers, SDK abstractions, and operational overhead. The 10-stage
sequential SOP with a single escalation pattern does not justify this level of infrastructure.
These platforms are appropriate candidates when TechNova OS needs to run 50+ concurrent
discoveries across multiple Digital Employees — flagged as a v3 architectural option.

## References

- Feature Spec: `specs/001-bds-001-discovery/spec.md` — FR-036 (WebSocket), FR-042–FR-044 (n8n deprecation)
- Implementation Plan: `specs/001-bds-001-discovery/plan.md` — §Phase 0 v2 Addendum, §FastAPI Orchestrator Design
- Tasks: `specs/001-bds-001-discovery/tasks.md` — T115 (WebSocket), T115 (orchestrator), T124 (APScheduler)
- Related ADRs: ADR-003 (superseded — orchestration component), ADR-002 (memory — n8n Data Store preserved for episodic layer)
- PHR: `history/prompts/001-bds-001-discovery/014-technova-os-v1-architecture-redesign.spec.prompt.md`
