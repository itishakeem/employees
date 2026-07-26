# ADR-007: Modular Monolith Platform with Employee Registry

- **Status:** Accepted
- **Date:** 2026-07-23
- **Feature:** 003-technova-os-platform
- **Context:** BDS-001 and SDR-002 shipped as two nominally separate projects (`BDS-001/`, `SDR-002/`), but SDR-002 was never actually independent: it has no dependency manifest of its own, and runs entirely inside BDS-001's Python environment via a `sys.path.insert` in `SDR-002/backend/conftest.py` and again in `BDS-001/backend/api/main.py`. The frontend mirrors this: `BDS-001/frontend` pulls in SDR-002's four loose UI components through a custom webpack `resolve.alias` and a matching `tsconfig.json` `paths`/`include` entry that compiles SDR-002's `.tsx` files directly into BDS-001's TypeScript program. `SDR-002/frontend` has no `package.json`, `next.config`, or `app/` directory — it cannot run as a standalone project. This got outreach shipped quickly, but left every downstream concern (navigation, the employee-status table, deployment) built around a fiction of two independent apps that doesn't hold up: `docker-compose.yml`'s `dashboard` service already builds from `./frontend`, a directory that doesn't exist at repo root, and `api/routers/employees.py` hardcodes a `de.id = 'sdr-002'` join condition because no `sdr-002` row exists in `digital_employees` to join against normally. The platform's own stated goal — a single dashboard governing an arbitrary number of digital employees — requires resolving this before employee #3 makes the coupling worse.

## Decision

**Cluster: Single Backend/Frontend + Employee Runtime + Registry-Based Discovery**

- **Physical structure**: One FastAPI backend (`backend/`, promoted from `BDS-001/backend/` via `git mv`) and one Next.js frontend (`frontend/`, promoted from `BDS-001/frontend/`). `SDR-002/backend/sdr/` moves under `backend/employees/sdr_002/`; `SDR-002/frontend`'s four components move under `frontend/src/components/employees/sdr-002/`. `SDR-002/` and the stray `BDS-001/src/` and empty root `dashboard/` directories are deleted once the move is verified.
- **No cross-project hacks**: the `sys.path` injection and the `@sdr-002` webpack/tsconfig alias are deleted outright, not preserved as a fallback. Imports resolve because everything is one Python package and one TypeScript program, not because of a bridge between two.
- **Employee Runtime**: a `backend/runtime/` layer owns an `EmployeeRegistry` that discovers employees by globbing `backend/employees/*/blueprint.py` at startup, importing each, and calling its `register(runtime) -> EmployeeBlueprint` function. No central Python list of employees is maintained by hand anywhere.
- **Registry-driven surfaces**: dashboard navigation (`Sidebar.tsx`) and the employee list/status table (`digital_employees`, extended with `capabilities`/`health`/`version`) are both driven from the registry's output, not hardcoded per employee.
- **Import direction rule**: `backend/shared/` never imports from `backend/employees/*`; one employee package never imports from another; only `backend/runtime/` and `api/main.py` (the composition root) import employee packages, and only through registry discovery.

This is codified as Constitution v1.2.0, Part IV, Principles XIII (Modular Monolith, Not Fragmented Services) and XIV (Registry-Only Employee Discovery).

## Consequences

### Positive

- Adding employee #3 requires only a new `backend/employees/<id>/` package with a `blueprint.py` and a seed row — no edits to `Sidebar.tsx`, `main.py`, or any other employee's code.
- Eliminates an entire class of bugs the current coupling produces: the broken `docker-compose.yml` build context, the hardcoded `sdr-002` SQL join, the unrunnable `SDR-002/frontend`.
- One dependency set, one test suite, one Docker image per side (backend/frontend) — no risk of the two projects' environments drifting apart, which they already hadn't (SDR-002 had zero deps of its own) but were structurally set up to.
- `git mv` preserves file history for both moved trees.

### Negative

- Phase 1 (the physical move) is the single highest-blast-radius step in the whole migration — nearly every backend import path and both frontend build configs change at once. Mitigated by doing it as one deliberate, test-gated commit rather than a series of partial moves (see research.md, "Phase 1 sequencing risk").
- Employee packages can no longer be developed or deployed as fully separate services if that's ever desired later (e.g. independent scaling). Accepted for v1: this is a single-operator local platform, not a multi-tenant SaaS; the modular-monolith boundary (`backend/employees/*`) keeps a future extraction possible without redesigning from scratch.

## Alternatives Considered

- **Keep the current two-project structure, just formalize the bridge** (e.g., publish SDR-002 as an installable local package instead of a `sys.path` hack): rejected — still two dependency sets, two Docker build contexts, two places for the same shared capability (memory, WebSocket) to diverge, and doesn't remove the `@sdr-002` frontend alias problem at all.
- **True microservices** (SDR-002 as its own deployed service, BDS-001 calling it over HTTP): rejected — SDR-002 has no independent scaling or deployment need today, this is a personal-use local platform, and network-boundary overhead (auth propagation, service discovery, distributed tracing) is complexity with no payoff at current scale. Revisit only if a future employee genuinely needs independent deployment.
- **Central Python list/dict of registered employees, manually maintained**: rejected — this is the same hardcoding problem in a different location; it reproduces the `Sidebar.tsx`-array anti-pattern in the backend instead of removing it.
- **Config-only (YAML) employee registration**: rejected for v1 — employees need to register real FastAPI routers, WebSocket routes, and scheduler jobs, which are code objects. A config-only registry would still need a code-level registration step, adding indirection without removing it.

## References

- Feature Spec: specs/003-technova-os-platform/spec.md (User Story 1, User Story 4; FR-001, FR-002, FR-012, FR-013)
- Implementation Plan: specs/003-technova-os-platform/plan.md
- Research: specs/003-technova-os-platform/research.md ("Employee discovery mechanism", "Phase 1 sequencing risk")
- Constitution: .specify/memory/constitution.md v1.2.0, Part IV, Principles XIII–XIV
- Related ADRs: ADR-005 (TechNova OS v1 — Presentation Layer, which first proposed a `digital_employees` registry table this ADR now completes the runtime side of), ADR-008 (Unified Approval Center Data Model, which depends on this registry for `employee_id`), ADR-004 (Orchestration — asyncio Replaces n8n, whose in-process event-bus state is why the Phase 6 worker split needs no additional bridging, per ADR-009)
