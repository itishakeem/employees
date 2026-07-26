---
id: "004"
title: SDR-002 Outreach Implementation Tasks
stage: tasks
date: 2026-07-21
surface: agent
model: claude-sonnet-4-6
feature: SDR-002
branch: 002-sdr-002-outreach
user: Abdul Hakeem
command: /sp.tasks
labels: ["tasks", "sdr-002", "outreach", "implementation"]
links:
  spec: specs/001-bds-001-discovery/001-sdr/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - specs/001-bds-001-discovery/001-sdr/tasks.md
tests:
  - n/a
---

## Prompt

on specs\001-bds-001-discovery\001-sdr\spec.md

## Response snapshot

Generated tasks.md for SDR-002 at specs/001-bds-001-discovery/001-sdr/tasks.md.

7 phases, 63 tasks total:
- Phase 1 Setup: T001–T005 (5 tasks)
- Phase 2 Foundational: T006–T018 (13 tasks — DB migrations + base models + utilities)
- Phase 3 US1 (P1 MVP): T019–T033 (15 tasks — validation, extraction, gate, email/linkedin/call-notes generation, orchestrator, API)
- Phase 4 US2 (P2): T034–T041 (8 tasks — approval endpoints, dashboard approval UI, WebSocket wiring)
- Phase 5 US3 (P3): T042–T048 (7 tasks — sequence prompt, stage_06, timeline UI, sequence endpoint)
- Phase 6 US4 (P4): T049–T055 (7 tasks — CRM stage, list/CRM/PATCH endpoints, campaign list dashboard)
- Phase 7 Polish: T056–T063 (8 tasks — duplicate guard, max-regen guard, escalation WS, offer library CLI, scenario tests, contract tests)

## Outcome

- ✅ Impact: 63 immediately-executable tasks covering all 26 FRs and 9 SCs; every task has an exact file path.
- 🧪 Tests: 4 test tasks generated (T060–T063) — scenario + contract tests
- 📁 Files: specs/001-bds-001-discovery/001-sdr/tasks.md
- 🔁 Next prompts: /sp.implement to begin executing tasks (MVP = Phase 1 + Phase 2 + Phase 3)
- 🧠 Reflection: US1 (MVP) is independently deliverable after Phases 1–3 complete. US2 and US3 both depend on US1 but are otherwise independent of each other and can be developed in parallel.

## Evaluation notes (flywheel)

- Failure modes observed: check-prerequisites.ps1 defaulted to BDS-001/specs path; ignored and used correct spec path directly
- Graders run and results (PASS/FAIL): all 63 tasks follow checklist format (checkbox + ID + [P]? + [Story]? + description + file path) — PASS
- Prompt variant (if applicable): n/a
- Next experiment (smallest change to try): Run /sp.implement starting with Phase 1 + Phase 2 tasks to unblock all user stories
