---
id: "001"
title: Add SDR-002 to Project Constitution
stage: constitution
date: 2026-07-21
surface: agent
model: claude-sonnet-4-6
feature: none
branch: 001-bds-001-discovery
user: Abdul Hakeem
command: /sp.constitution
labels: ["constitution", "sdr-002", "tdef", "governance"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .specify/memory/constitution.md
tests:
  - n/a
---

## Prompt

now read this file and update constitution SDR-002\SDR-employee.md

## Response snapshot

Read SDR-002\SDR-employee.md and the existing constitution at .specify/memory/constitution.md.

Expanded the constitution from BDS-001-only to project-wide (TechNova Digital Employee Framework — TDEF).
All six existing BDS-001 shared principles promoted to project-wide scope.
Added Part III — SDR-002 Sales Development Representative containing:
- Principle VII: Personalization is Mandatory
- Principle VIII: Human-Gated Sending
- Principle IX: Evidence-Only Outreach
- Principle X: Value-Driven Follow-up
- Principle XI: Confidence-Gated Escalation
- Principle XII: Consultative, Not Promotional
- SDR-002 Guardrails & Permissions
- SDR-002 Scope Boundaries

Version bumped 1.0.0 → 1.1.0 (MINOR — new section added).
Last Amended date updated to 2026-07-21.

## Outcome

- ✅ Impact: Constitution now governs both BDS-001 and SDR-002 under a unified TDEF framework; six new SDR-002 principles added with rationale.
- 🧪 Tests: n/a
- 📁 Files: .specify/memory/constitution.md (updated), history/prompts/constitution/001-add-sdr-002-to-project-constitution.constitution.prompt.md (created)
- 🔁 Next prompts: /sp.adr for significant SDR-002 architectural decisions; /sp.specify to create SDR-002 spec using this constitution as constraint
- 🧠 Reflection: SDR-002 principles naturally complement BDS-001 principles — the personalization mandate (Principle VII) directly extends the Evidence Driven principle (Principle II) into the outreach layer.

## Evaluation notes (flywheel)

- Failure modes observed: none
- Graders run and results (PASS/FAIL): n/a
- Prompt variant (if applicable): n/a
- Next experiment (smallest change to try): Run /sp.specify for SDR-002 referencing this constitution to verify constraint propagation works end-to-end.
