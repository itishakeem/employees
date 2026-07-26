# Research: TechNova OS v1 — Modular Monolith Platform

No `NEEDS CLARIFICATION` markers remain in the Technical Context — every open question below was
resolved during the approved plan-mode session (`C:\Users\USER\.claude\plans\mellow-finding-milner.md`),
which included direct verification of the current codebase (Docker files, auth, LLM clients,
memory systems, WebSocket handlers, dependency manifests) rather than assumption. This document
records the decisions and why the alternatives were rejected.

## Employee discovery mechanism

**Decision**: Filesystem auto-discovery. `EmployeeRegistry.discover()` globs
`backend/employees/*/blueprint.py` at startup, imports each module, and calls its
`register(runtime) -> EmployeeBlueprint` function.

**Alternatives considered**:
- *Central Python list of employees, manually maintained* — rejected: this is the exact pattern
  the platform is escaping (today's hand-edited `Sidebar.tsx` array and `main.py`'s manual router
  mounts are both this anti-pattern already).
- *YAML/JSON blueprint files, framework reads config only* — rejected for v1: employees need to
  register real FastAPI routers, WebSocket routes, and scheduler jobs, which are code objects,
  not declarative config. A config-only registry would need a second code-level registration step
  anyway, adding indirection without removing it. Revisit if a future employee is simple enough
  to be purely declarative.

## Worker process and Redis's role

**Decision**: Redis is used narrowly, as the job store (`RedisJobStore`) for an APScheduler
instance running in a dedicated `worker` container — not as a cache and not as a message broker.

**Alternatives considered**:
- *Adopt Celery/RQ now* — rejected: the platform has exactly three scheduled jobs (reply poller,
  weekly report, new follow-up-sequence sender), all short-lived DB/API calls. A full task-queue
  framework is complexity out of proportion to that workload.
- *Keep APScheduler in-process with the API* — rejected: the user's own requirement lists a
  separate `Worker` service; verified during plan review that this split is safe today because
  the scheduled jobs touch only DB/Gmail/LLM state, not the orchestrator's in-process
  `asyncio.Queue` event-bus state (which stays in the API process, used by `BackgroundTasks`
  pipelines and their WebSocket routes — unaffected by moving the *scheduler* out).
- *Redis pub/sub bridging the WebSocket event bus now* — deferred, not rejected: only needed if
  the API process is later horizontally scaled to multiple replicas. Not required for a
  single-operator local platform; adding it now would be speculative infrastructure.

## Unified approvals data model

**Decision**: One `approvals` table with a `kind` discriminator (`bds_escalation`,
`sdr_outreach_message`, extensible to future employees) and a JSONB `context` column for
kind-specific fields, plus common columns (`employee_id`, `status`, `subject`, `requested_by`,
`resolved_by`, `resolved_at`, `resolution_note`).

**Alternatives considered**:
- *One table per employee's approval type* — rejected: directly violates Constitution
  Principle XV (One Approval Center) and doesn't scale past employee #2.
- *Fully generic EAV (entity-attribute-value) schema* — rejected: unnecessary complexity for a
  small, known set of kinds; JSONB context gets the same flexibility with simpler queries.

This also resolves the known bug where `GET /api/escalations` queries a nonexistent `escalations`
table — once repointed at the unified `approvals` table (`kind = 'bds_escalation'`), the dead
endpoint is fixed as a side effect rather than patched independently.

## Memory unification

**Decision**: SDR-002's file/dict-based `episodic.py`/`semantic.py`/`working.py` are
reimplemented against BDS-001's existing Postgres-backed `MemoryLayer` interface
(`backend/shared/memory/`), as new SDR-specific repositories — not a second parallel system.

**Alternatives considered**:
- *Leave SDR's memory as-is, unify only at the API-response shape* — rejected: this is
  surface-level compatibility, not the actual duplicated-implementation problem Principle XIII
  prohibits; it would also block a real cross-employee Memory Explorer page.
- *Move BDS-001 onto SDR's simpler file-based memory* — rejected: BDS-001's is already
  Postgres-backed and production-appropriate; SDR's was a fast-shipping shortcut, not a better
  design.

## WebSocket / real-time updates

**Decision**: One `ConnectionManager`/`EventBus` shared service replaces the two near-identical,
copy-pasted `asyncio.Queue`-polling WebSocket handlers (`api/websocket/progress.py` and SDR's
outreach progress route).

**Alternatives considered**: *Leave both handlers* — rejected, direct Principle XIII violation
and a maintenance burden (two places to fix the same class of bug).

## Sandbox / test mode

**Decision**: A `TEST_MODE` flag (platform-level, default `true`) is checked at the point of
every real external action (inside the Gmail send call itself), not only at campaign-creation
time — so no code path can reach a real client by skipping an earlier check.

**Alternatives considered**: *Gate only at campaign/message creation* — rejected: leaves a gap
if a message is created before the flag changes, or if a future code path calls the send
function directly; checking at the point of the actual external call is the only place a
guarantee can be made.

## Error handling

**Decision**: A single FastAPI `app.exception_handler(Exception)` returns a structured JSON
error body (`{"error": {"code", "message"}}`) to the client and logs full detail (including
stack trace) server-side only — satisfying Principle XVII without duplicating handling per
router.

**Alternatives considered**: *Per-router try/except* (today's pattern, inconsistently applied)
— rejected as the primary mechanism; kept only for routers needing a more specific error code
than the generic handler provides.

## Phase 1 sequencing risk

**Decision**: Phase 1 (the directory promotion) is scoped as a single, deliberate, behavior-free
commit gated by the full test suite and a working `docker compose up` — not a series of partial
moves — specifically because plan review identified that a half-migrated intermediate state
(some imports fixed, some not) would be materially harder to debug than doing the move in one
pass with a clear before/after gate.
