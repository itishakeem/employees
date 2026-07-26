# Implementation Plan: TechNova OS v1 — Modular Monolith Platform

**Branch**: `003-technova-os-platform` | **Date**: 2026-07-23 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/003-technova-os-platform/spec.md`

**Note**: This template is filled in by the `/sp.plan` command. Full architecture rationale,
current-state audit findings, and phase-by-phase risk analysis live in the approved plan-mode
document at `C:\Users\USER\.claude\plans\mellow-finding-milner.md` — this plan.md is the
SDD-canonical, versioned record derived from it; treat the plan-mode doc as background research,
not a second source of truth.

## Summary

BDS-001 and SDR-002 are merged from two semi-independent projects (held together today by a
`sys.path` injection and a cross-repo webpack/tsconfig alias) into one modular-monolith
platform: a single FastAPI backend and a single Next.js dashboard, coordinated by an Employee
Runtime with an auto-discovering Employee Registry. All human-gated actions move into one
Approval Center. Duplicated implementations (two memory systems, two WebSocket handlers) are
consolidated into shared services. Sandbox mode defaults safe; Gmail failures become visible and
retryable; the generated follow-up sequence is actually sent; a global exception handler and
frontend error states remove the last silent-failure paths. The whole stack starts locally with
one `docker compose up` (Postgres, Redis, API, Worker, Frontend).

Delivery is phased (six phases, detailed in Project Structure below); this plan and the
Phase 1 task breakdown are what `/sp.tasks` consumes next.

## Technical Context

**Language/Version**: Python 3.11 (backend), TypeScript 5.6 / Node 20 (frontend) — both already
in use, unchanged by this migration.
**Primary Dependencies**: Backend — FastAPI, uvicorn, psycopg2 (raw SQL, no ORM), APScheduler,
python-jose, passlib[bcrypt], anthropic/openai SDKs, tavily-python (all already in
`BDS-001/backend/requirements.txt`, to be promoted unchanged); **new**: a Redis client
(`redis`/`apscheduler[redis]`) for the worker's job store. Frontend — Next.js 15, React 19,
TanStack Query, Zustand, Radix UI primitives, Tailwind (all already in
`BDS-001/frontend/package.json`).
**Storage**: PostgreSQL 15 (existing, `docker-compose.yml`) — additive migrations only, no
destructive schema changes. **New**: Redis 7 (job store for the worker process only; not a
cache and not a message broker in v1 — see research.md).
**Testing**: pytest (backend, existing suites in `BDS-001/backend/tests` and
`SDR-002/backend/tests`, merged under `backend/tests/` in Phase 1); `tsc --noEmit` + `next build`
as the frontend correctness gate (no frontend test runner exists today; none is introduced by
this feature — out of scope).
**Target Platform**: Linux containers via Docker Compose, for local single-operator use
(existing `BDS-001/backend/Dockerfile`, `BDS-001/frontend/Dockerfile`, promoted unchanged).
**Project Type**: Web application (frontend + backend) — already the detected structure.
**Performance Goals**: Single-operator, local, low-concurrency use — no specific throughput
target; dashboard reads should feel instant (sub-second) on local hardware. Not a scale-driven
feature.
**Constraints**: Single-operator platform (no multi-tenant auth model in v1); zero real external
communication permitted while sandbox mode is enabled (Constitution Principle XVI); zero
unhandled errors may reach the operator as raw stack traces (Principle XVII).
**Scale/Scope**: 2 digital employees today (BDS-001, SDR-002), architecture must support
additional employees via registration only (Principle XIV) — no specific target count for v1.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

This feature is the direct implementation of Constitution Part IV (Platform Architecture,
v1.2.0), so the gate is whether the design below satisfies each new principle, plus the
pre-existing platform-relevant principle from Part III:

| Principle | Gate | Status |
|---|---|---|
| XIII. Modular Monolith, Not Fragmented Services | Target structure is one `backend/`, one `frontend/`; Phase 1 explicitly removes the `sys.path` injection and `@sdr-002` alias | PASS (by design) |
| XIV. Registry-Only Employee Discovery | `EmployeeRegistry.discover()` globs `backend/employees/*/blueprint.py`; `Sidebar.tsx` and `digital_employees` queries stop hardcoding employee ids (Phase 2) | PASS (by design) |
| XV. One Approval Center | Single `approvals` table (`kind` discriminator + JSONB `context`) and one `/api/approvals` surface replace per-employee approval tables/pages (Phase 3/5) | PASS (by design) |
| XVI. Safe by Default | `TEST_MODE` flag, default on, checked at the point of every real external action, not just at creation time (Phase 4) | PASS (by design) |
| XVII. No Silent Failure | Failed sends recorded with reason + surfaced via Notification service; global FastAPI exception handler (Phase 3/4) | PASS (by design) |
| VIII. Human-Gated Sending (Part III, generalized by XV) | Sending remains triggered only by a recorded approval decision — unchanged behavior, just unified across employees | PASS (unchanged) |

No violations requiring Complexity Tracking justification. Re-checked after Phase 1 design
(directory move only, no behavior change) — still PASS; Phases 2–6 each get their own gate
re-check when their detailed plan is written, per the phased `/sp.plan`+`/sp.tasks` approach.

## Project Structure

### Documentation (this feature)

```text
specs/003-technova-os-platform/
├── plan.md              # This file
├── research.md           # Phase 0 output
├── data-model.md          # Phase 1 output
├── quickstart.md          # Phase 1 output
├── contracts/              # Phase 1 output
└── tasks.md                # Phase 2 output (/sp.tasks — Phase 1 of the migration only; later
                             #   migration phases get their own tasks.md revisions as they begin)
```

### Source Code (repository root)

```text
employees/                        (repo root)
  backend/                        <- promoted from BDS-001/backend/ (git mv, Phase 1)
    api/                          HTTP layer only: routers, deps, auth, websocket endpoints,
                                   global exception handler, scheduler-trigger endpoints
    runtime/                      Employee Runtime: EmployeeRegistry, EmployeeBlueprint,
                                   EventBus, orchestrator base (Phase 2)
    employees/
      bds_001/                    BDS-specific stages/prompts/models, exposes register(runtime)
      sdr_002/                    <- promoted from SDR-002/backend/sdr/ (Phase 1), exposes
                                   register(runtime) (Phase 2)
    shared/                       config, llm client, memory (one interface, both employees),
                                   notification service, approval engine, report engine,
                                   websocket ConnectionManager, db/storage (Phase 3)
    migrations/                   consolidated; SDR's 5 renumbered to continue after the real
                                   max (010_report_and_resume.sql) → 011–015 (Phase 1)
    worker/                       separate entrypoint: APScheduler + RedisJobStore; reply-poller,
                                   weekly report, follow-up-sequence sender (Phase 4/6)
    tests/, Dockerfile, requirements.txt
  frontend/                       <- promoted from BDS-001/frontend/ (Phase 1); @sdr-002 alias
                                   deleted; SDR-002's 4 components physically moved into
                                   src/components/employees/sdr-002/
    src/app/(dashboard)/{approvals, settings}/   new unified pages (Phase 5)
    src/components/layout/Sidebar.tsx            becomes registry-driven (Phase 2)
  specs/003-technova-os-platform/  this feature's own docs (this directory)
  docker-compose.yml               postgres, redis, api, worker, frontend (Phase 1 fixes the
                                   existing drift; Phase 6 adds redis + worker)
```

**Structure Decision**: Web application (frontend + backend), consolidated from today's
`BDS-001/{backend,frontend}` + `SDR-002/{backend,frontend}` into the single `backend/`/
`frontend/` tree above. This is a promotion via `git mv` (history-preserving), not a rewrite.
Import direction rule, enforced from Phase 1 onward: `shared/` never imports from
`employees/*`; `employees/bds_001` never imports from `employees/sdr_002` or vice versa; only
`runtime/` and `api/main.py` (the composition root) import employee packages, and only through
the registry's auto-discovery.

## Complexity Tracking

*No Constitution Check violations — table intentionally omitted.*

## Delivery Phases (detail beyond Phase 1 is architectural scope, not task-level)

1. **Phase 1 — Mechanical restructure.** No business-logic changes. `git mv` both projects into
   `backend/`/`frontend/`, delete the `sys.path` hack and `@sdr-002` alias, fix imports, delete
   confirmed-dead files (`BDS-001/src/config.py`, orphaned pre-merge stage files, empty root
   `dashboard/`), renumber SDR's migrations, fix `docker-compose.yml` build contexts. Gate: full
   `pytest` suite green (including the 6 known regressions), `tsc --noEmit` + `next build` clean,
   `docker compose up` starts postgres+api+frontend cleanly. **This is what `/sp.tasks` breaks
   down next.**
2. **Phase 2 — Employee Registry & Runtime.** `EmployeeBlueprint`, `EmployeeRegistry.discover()`,
   registry-driven `Sidebar.tsx`, extend + correctly seed `digital_employees`.
3. **Phase 3 — Shared Services.** One `ConnectionManager`/`EventBus`, one Postgres-backed memory
   interface for both employees, unified `approvals` table + service, new Notification service.
4. **Phase 4 — Audit-fix business logic.** Visible/retryable Gmail failures, `TEST_MODE` default
   on, `POST /api/assignments` contract alignment, global exception handler, frontend error/retry
   states, follow-up-sequence sender.
5. **Phase 5 — Unified Approval Center UI + Settings.** `/approvals`, `/settings` pages; final
   nav: Dashboard, Employees, Assignments, Companies, Reports, Approvals, Memory, Analytics,
   Settings.
6. **Phase 6 — Docker Compose finalization.** Add `redis` (RedisJobStore, not a cache) and
   `worker` services; `docker compose up` becomes the single command for the full stack.

Each phase after Phase 1 begins with its own `/sp.plan` + `/sp.tasks` pass once the prior
phase's gate is green, so later phases reflect what Phase 1 actually looked like rather than a
plan written before it existed.
