---
id: "014"
title: TechNova OS v1 Architecture Redesign
stage: spec
date: 2026-07-19
surface: agent
model: claude-fable-5
feature: 001-bds-001-discovery
branch: 001-bds-001-discovery
user: Abdul Hakeem
command: (inline prompt — full architecture redesign request)
labels: ["spec", "plan", "tasks", "dashboard", "fastapi", "nextjs", "architecture", "n8n-removal", "sdd"]
links:
  spec: specs/001-bds-001-discovery/spec.md
  ticket: null
  adr: history/adr/ADR-001-business-first-design-constraint.md
  pr: null
files:
  - specs/001-bds-001-discovery/spec.md
  - specs/001-bds-001-discovery/plan.md
  - specs/001-bds-001-discovery/tasks.md
tests:
  - (no new tests added — documentation phase only)
---

## Prompt

Before implementation, I want you to redesign the project using our Spec-Driven Development (SDD) workflow so the architecture remains consistent and future-proof.

Objective

Transform the current backend-only Digital Employee into TechNova OS v1, a functional web application where BDS-001 (Business Discovery Specialist) is the first Digital Employee managed through a professional dashboard.

Important: We are not changing the Digital Employee architecture or business logic. We are adding a presentation layer and updating the design artifacts before implementation.

Mandatory Process (Do NOT Skip)

Follow the SDD lifecycle strictly.

Review the existing project completely.
Review the current Digital Employee blueprint (employee.md).
Review all existing design artifacts.
Update them where necessary to support the new dashboard.
Only after the documentation is complete should implementation begin.

Update the following documents first:

spec.md
plan.md
tasks.md

Do not implement features before these documents accurately describe the new architecture.

Architectural Goal

The project should become:

TechNova OS → Next.js Dashboard → FastAPI Backend → Digital Employee Runtime → BDS-001 → Reasoning Engine → Memory → Tools

The dashboard is an interface for operating Digital Employees.
The Digital Employee remains independent of the UI.

Dashboard Scope (v1)

Only implement support for one employee: BDS-001 — Business Discovery Specialist.
However, design everything so additional employees can be added later without restructuring the project.

[Full details: Authentication, Dashboard, Employees, Employee Detail, Assignment Progress, Companies, Company Detail, Reports, Memory Explorer, Analytics — as provided verbatim in user message]

UI Requirements: Next.js 15, React 19, TypeScript, Tailwind CSS, shadcn/ui, TanStack Query, Zustand. Professional SaaS design. Dark mode. Responsive.

Backend Requirements: Retain FastAPI, PostgreSQL, SQLAlchemy, Existing Memory Architecture. Remove n8n from active implementation (do not delete assets).

Architecture Rules: Strict separation between UI / API / Runtime / Reasoning / Memory / Tools. Digital Employee must remain completely independent of the dashboard.

Deliverables: Update spec.md, plan.md, tasks.md — then implement.

## Response snapshot

Conducted a full review of all existing artifacts before any changes:
- employee.md (BDS-001 blueprint, 1,980 lines) — unchanged
- spec.md (6 user stories, FR-001–FR-029) — extended with 10 new dashboard user stories + FR-030–FR-044
- plan.md (original n8n orchestration architecture) — updated with full-stack architecture, new component roles, asyncio orchestrator design, API contract additions, n8n removal rationale
- tasks.md (103 tasks T001–T103, all complete) — extended with 66 new tasks (T104–T169) across Phases 10–12

Key architectural decisions encoded in the updated documents:
1. FastAPI backend replaces n8n as the orchestrator (existing Python stage modules called as functions via asyncio background task)
2. WebSocket endpoint pushes real-time stage progress to the dashboard
3. Two new PostgreSQL migrations (007_users, 008_employee_registry) — no changes to existing 6 migrations
4. N8N_HOST changed from _require() to _optional() in config.py (documented in tasks, not yet applied)
5. digital_employees registry table enables future employees to auto-appear in the dashboard
6. Dashboard makes zero direct calls to Claude, Tavily, or PostgreSQL — all go through FastAPI

## Outcome

- ✅ Impact: All three SDD design artifacts updated to accurately describe TechNova OS v1. No code was written. The architecture is fully designed before implementation begins.
- 🧪 Tests: No new test files created. Phase 12 task list includes tests/api/test_e2e.py and existing runtime test preservation checks.
- 📁 Files: specs/001-bds-001-discovery/spec.md (extended: +450 lines), specs/001-bds-001-discovery/plan.md (updated: architecture rewritten, +200 lines), specs/001-bds-001-discovery/tasks.md (extended: +200 lines, T104–T169)
- 🔁 Next prompts: /sp.implement or manual implementation of Phase 10 (FastAPI Backend) → Phase 11 (Next.js Dashboard) → Phase 12 (Integration)
- 🧠 Reflection: The existing runtime (src/) is architecturally clean and does not need modification. The main design challenge was replacing n8n's orchestration role without touching any runtime module — solved by calling stage functions directly from a FastAPI asyncio background task. The digital_employees registry table is the extensibility mechanism that allows future employees to appear automatically in the dashboard.

## Evaluation notes (flywheel)

- Failure modes observed: none — SDD process followed strictly; no code written before documentation complete
- Graders run and results (PASS/FAIL): n/a (documentation phase)
- Prompt variant (if applicable): n/a
- Next experiment (smallest change to try): Implement T104–T105 (add FastAPI deps, make N8N_HOST optional) as the lowest-risk first code change to validate the n8n removal approach
