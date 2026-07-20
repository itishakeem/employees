---
id: "002"
title: "BDS-001 ADR Business First Constraint"
stage: constitution
date: 2026-07-18
surface: agent
model: claude-sonnet-4-6
feature: none
branch: master
user: Abdul Hakeem
command: /sp.adr business-first-design-constraint
labels: ["adr","constitution","bds-001","business-first","tdef","architecture"]
links:
  spec: null
  ticket: null
  adr: history/adr/ADR-001-business-first-design-constraint.md
  pr: null
files:
  - history/adr/ADR-001-business-first-design-constraint.md
tests:
  - null
---

## Prompt

/sp.adr business-first-design-constraint

## Response snapshot

Applied three-part significance test to the "Business First" architectural constraint
suggested after constitution authoring. All three criteria passed (cross-cutting impact,
multiple alternatives considered, long-term architectural consequence). No existing ADRs
found in history/adr/. Created ADR-001 at history/adr/ADR-001-business-first-design-constraint.md
documenting the decision cluster: capability definition order, technology exclusion at
employee level, traceability requirement, scope lock. Documented three rejected alternatives
(Technology-First, Hybrid, Framework-Prescribed).

## Outcome

- ✅ Impact: ADR-001 created and accepted. Foundational engineering constraint for BDS-001
  and TDEF documented with full context, consequences, and alternatives.
- 🧪 Tests: Not applicable for ADR authoring.
- 📁 Files: history/adr/ADR-001-business-first-design-constraint.md (created)
- 🔁 Next prompts: /sp.specify to create BDS-001 functional spec; /sp.adr for additional
  architecture decisions once plan.md exists.
- 🧠 Reflection: No plan.md existed (pre-spec phase), so planning context was derived
  from the constitution and blueprint directly. The significance test confirmed this
  decision is genuinely cross-cutting — not a trivial implementation detail.

## Evaluation notes (flywheel)

- Failure modes observed: Prerequisites script failed (expected — no feature dir yet);
  handled gracefully by proceeding from constitution context.
- Graders run and results (PASS/FAIL): Significance test PASS (all 3 criteria met)
- Prompt variant (if applicable): none
- Next experiment (smallest change to try): After /sp.specify, revisit whether a second
  ADR is needed for the "Evidence Driven" constraint, which also has architectural
  implications (confidence scoring system, escalation triggers).
