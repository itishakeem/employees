# ADR-009: Worker/Redis Scoping — Job Store Only, Not a Task Queue or Broker

- **Status:** Accepted
- **Date:** 2026-07-23
- **Feature:** 003-technova-os-platform
- **Context:** The platform's local Docker Compose environment is required to include Redis and a separate Worker service (alongside Postgres, API, and Frontend). Today, all scheduled work — the SDR-002 reply poller and a weekly report job — runs as in-process APScheduler jobs inside the API's own `uvicorn` process (`api/scheduler/reply_poller.py`, `weekly.py`), registered at `lifespan()` startup. No task queue, message broker, or Redis usage exists anywhere in the repo today (verified by a repo-wide grep for `celery`, `dramatiq`, `rq`, `redis` — zero hits). This ADR decides what Redis is actually *for*, since introducing it without a concrete purpose would be speculative infrastructure the platform doesn't yet need.

## Decision

**Cluster: Dedicated Worker Process + RedisJobStore (Not a Task Queue, Not a Pub/Sub Broker)**

- A new `worker` container runs the same codebase as `api` but with a different entrypoint (`backend/worker/`), hosting an APScheduler instance whose job store is Redis-backed (`RedisJobStore`), not the in-memory default.
- The three scheduled jobs — reply poller, weekly report, and the new follow-up-sequence sender (Phase 4) — move from the API process into this worker process.
- Redis's only role in v1 is that job store: it makes scheduled jobs persist across a worker restart instead of resetting, and lets the worker be a separate container from `api` without the two needing to coordinate scheduling state directly.
- Redis is explicitly **not** used as an application cache and **not** used as a message broker or task queue (no Celery/RQ/Dramatiq is introduced).
- The in-process orchestrator event-bus state (the `asyncio.Queue`-based dict that WebSocket routes poll, driven by `BackgroundTasks`-launched pipelines) stays in the `api` process, unaffected by this split — verified during plan review that none of the three scheduled jobs touch that state, only DB/Gmail/LLM calls, so no additional bridging (e.g. Redis pub/sub for cross-process events) is needed to make this split safe.

## Consequences

### Positive

- Satisfies the explicit requirement for a `Worker` service and Redis in Docker Compose with a real, load-bearing use rather than a decorative one.
- A slow or stuck scheduled job (e.g. a Gmail API hiccup during the reply poll) can no longer contend with the API process's request-handling — they're separate containers now.
- Scheduled jobs survive a restart of either container without silently losing pending work (directly satisfies spec.md FR-017), because job state lives in Redis, not in the process that might restart.
- Minimal new operational surface: one more container, one well-understood library integration (`apscheduler[redis]`), no new distributed-systems failure modes (no broker to lose messages, no worker pool to coordinate).

### Negative

- Does not, by itself, enable horizontally scaling the `api` process — if that's ever needed, the WebSocket event-bus (still a local in-process dict of queues) would need to move to something cross-process (e.g. Redis pub/sub), which this ADR deliberately defers rather than builds speculatively now.
- Two containers now share Redis for a single narrow purpose; if a genuine caching or pub/sub need arises later, that's an amendment to this ADR's scope, not an automatic extension — each new use should be justified on its own, not assumed because Redis is "already there."

## Alternatives Considered

- **Adopt Celery or RQ now, with Redis as the broker**: rejected — the platform has exactly three scheduled, short-lived jobs; a full task-queue framework (worker pools, task routing, retries-as-a-framework-concept) is complexity out of proportion to that workload, and APScheduler already does everything these three jobs need.
- **Keep APScheduler in-process with the API, skip the separate worker entirely**: rejected — conflicts with the platform's explicit Docker Compose requirement, and couples scheduled-job execution to API responsiveness (a slow job would compete with request handling in the same process).
- **Redis pub/sub bridging the WebSocket event bus now, in the same pass**: deferred, not rejected — only becomes necessary if the API is later scaled to multiple replicas, which is out of scope for a single-operator local platform. Revisiting this is a natural extension of this ADR if that need arises, not a new decision.

## References

- Feature Spec: specs/003-technova-os-platform/spec.md (User Story 3 acceptance scenario 3, User Story 5; FR-010, FR-016, FR-017)
- Implementation Plan: specs/003-technova-os-platform/plan.md (Phase 4, Phase 6)
- Research: specs/003-technova-os-platform/research.md ("Worker process and Redis's role")
- Constitution: .specify/memory/constitution.md v1.2.0, Part IV (general platform-architecture scope)
- Related ADRs: ADR-004 (Orchestration — asyncio Replaces n8n; its in-process event-bus design is exactly what this ADR verified does *not* need to change for the worker split to be safe), ADR-007 (Modular Monolith Platform with Employee Registry — the worker runs the same registry-discovered employee blueprints' `scheduler_jobs`, it does not duplicate them)
