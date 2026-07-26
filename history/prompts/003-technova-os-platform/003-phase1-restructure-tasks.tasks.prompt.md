---
id: 003
title: Phase 1 restructure tasks
stage: tasks
date: 2026-07-23
surface: agent
model: claude-sonnet-5
feature: 003-technova-os-platform
branch: 003-technova-os-platform
user: Abdul Hakeem
command: /sp.tasks
labels: ["platform-architecture", "migration", "phase-1"]
links:
  spec: specs/003-technova-os-platform/spec.md
  ticket: null
  adr: null
  pr: null
files:
 - specs/003-technova-os-platform/tasks.md
tests:
 - none (task-breakdown stage; no code changed)
---

## Prompt

Generate tasks.md for Phase 1 only (the mechanical restructure), as scoped in
specs/003-technova-os-platform/plan.md's "Delivery Phases" section: git-mv both projects into
backend/ and frontend/, delete the sys.path hack and @sdr-002 alias, fix imports, delete
confirmed-dead files, renumber SDR's migrations, fix docker-compose.yml build contexts, and get
the full test suite green (including the 6 known regressions). No business-logic changes belong
in this phase — anything from Phases 2-6 (registry, shared services, audit-fix business logic,
approval center UI, docker finalization) is explicitly out of scope for this tasks.md and will
get its own /sp.tasks pass later.

## Response snapshot

Generated `specs/003-technova-os-platform/tasks.md` covering only Phase 1 of the 6-phase
migration. Departed from the template's default per-user-story organization (Setup →
Foundational → one phase per P1/P2/P3 story) because Phase 1 has no independent user-facing
story of its own — every story in spec.md depends on this phase completing first — so the file
uses Setup (T001–T007, the directory promotion) + Foundational (T008–T024, hack removal / import
fixes / dead-code deletion / test-regression fixes) + a Gate phase (T025–T029, the verification
checklist plan.md defines as the Phase 1 exit criterion) instead. 29 tasks total, with explicit
file paths and grep commands for the discovery steps (finding lingering `@sdr-002` references,
confirming no cross-employee imports were introduced). Encoded research.md's "Phase 1 sequencing
risk" decision directly into the Implementation Strategy section: do the whole task list as one
deliberate unit before committing, not a series of partial moves.

## Outcome

- ✅ Impact: Phase 0 of the approved migration plan is now fully complete (spec, constitution
  amendment, 9 ADRs, plan/research/data-model/contracts/quickstart, specs+history consolidated,
  and now a concrete, executable Phase 1 task list) — the platform is ready to begin the actual
  code restructure.
- 🧪 Tests: none — task-breakdown stage. T025–T029 in the generated file are themselves the test
  plan for the next unit of work.
- 📁 Files: specs/003-technova-os-platform/tasks.md
- 🔁 Next prompts: execute T001–T029 (the actual `git mv` restructure), pausing for user
  check-in before starting given it is the highest-blast-radius step in the whole migration.
- 🧠 Reflection: Forcing every tasks.md to fit the per-user-story template shape would have been
  wrong here — Phase 1 is deliberately behavior-free infrastructure work, and mapping it onto
  fictional "stories" would have obscured the real dependency structure (everything in Setup
  before everything in Foundational before the Gate) rather than clarifying it. Departing from
  the template intentionally, with a stated reason, seemed better than a superficial fit.

## Evaluation notes (flywheel)

- Failure modes observed: none.
- Graders run and results (PASS/FAIL): task-format checklist (checkbox, ID, [P] where
  applicable, no [Story] label since none apply, file paths present) — PASS, self-checked against
  every task line.
- Prompt variant (if applicable): n/a
- Next experiment (smallest change to try): n/a
