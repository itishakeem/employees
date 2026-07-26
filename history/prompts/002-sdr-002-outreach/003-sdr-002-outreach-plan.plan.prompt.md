---
id: "003"
title: SDR-002 Outreach Architecture Plan
stage: plan
date: 2026-07-21
surface: agent
model: claude-sonnet-4-6
feature: SDR-002
branch: 002-sdr-002-outreach
user: Abdul Hakeem
command: /sp.plan
labels: ["plan", "sdr-002", "architecture", "outreach", "tdef"]
links:
  spec: specs/001-bds-001-discovery/001-sdr/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - specs/001-bds-001-discovery/001-sdr/plan.md
  - specs/001-bds-001-discovery/001-sdr/research.md
  - specs/001-bds-001-discovery/001-sdr/data-model.md
  - specs/001-bds-001-discovery/001-sdr/quickstart.md
  - specs/001-bds-001-discovery/001-sdr/contracts/outreach-campaign-input.json
  - specs/001-bds-001-discovery/001-sdr/contracts/outreach-campaign-output.json
  - specs/001-bds-001-discovery/001-sdr/contracts/approval-decision-request.json
  - specs/001-bds-001-discovery/001-sdr/contracts/crm-activity-record-output.json
tests:
  - n/a
---

## Prompt

on specs\001-bds-001-discovery\001-sdr\spec.md

## Response snapshot

Executed the full /sp.plan workflow on specs/001-bds-001-discovery/001-sdr/spec.md.

**Constitution Check**: All 12 principles (I–XII, including SDR-002-specific VII–XII) passed.
No violations detected. Complexity Tracking omitted.

**Phase 0 (Research)**: 9 decisions resolved in research.md:
- AI engine: claude-sonnet-4-6 (same as BDS-001, no new vendor)
- Prompt strategy: one Claude call per message type (6 calls/campaign)
- Confidence threshold default: 65 (configurable; higher than BDS-001's 60 due to brand impact)
- Outreach confidence scoring: 4-factor weighted score (BDR Quality, Personalization Depth, Offer Match, Decision Maker Clarity)
- Content validation: two-layer (structural pydantic + prohibited-phrase regex)
- Approval interface: new pages in existing TechNova OS Next.js dashboard
- CRM format: JSON output only (Version 1)
- Duplicate detection: 90-day rolling window by (bdr_report_id, decision_maker_id)
- Follow-up distinctiveness: required new_value_point field enforced at schema level

**Phase 1 (Design)**:
- plan.md: 9-stage pipeline, component roles, full request flow diagram, memory architecture, scoring design
- research.md: all 9 decisions with rationale and alternatives
- data-model.md: 8 entities (5 persisted tables + PersonalizationContext in-memory + OutreachConfidenceScore value object + ApprovalDecision state machine)
- quickstart.md: 8-step setup guide extending BDS-001 quickstart
- contracts/: 4 JSON Schema contracts (campaign input, campaign output, approval decision, CRM record)

SDR-002 integrates into TechNova OS as a second Digital Employee.
New source modules: sdr/ (Python runtime), api/routers/outreach.py, api/routers/approvals.py,
api/runtime/sdr_orchestrator.py, 3 new DB migrations, new dashboard pages.

## Outcome

- ✅ Impact: Complete architectural plan for SDR-002 covering all 26 FRs and 9 SCs from the spec.
- 🧪 Tests: n/a (plan stage)
- 📁 Files: 8 files created under specs/001-bds-001-discovery/001-sdr/
- 🔁 Next prompts: /sp.tasks to generate the implementation task list
- 🧠 Reflection: The key architectural insight is that SDR-002 adds zero new infrastructure — it reuses the existing Claude API key, FastAPI backend, PostgreSQL instance, and Next.js dashboard. The only new moving parts are the sdr/ Python runtime module and 3 DB migrations.

## Evaluation notes (flywheel)

- Failure modes observed: setup-plan.ps1 defaulted to BDS-001/specs path — used correct target path manually. Script needs --spec-path flag for non-default employee layouts.
- Graders run and results (PASS/FAIL): constitution check PASS (all 12 principles)
- Prompt variant (if applicable): n/a
- Next experiment (smallest change to try): Run /sp.tasks to generate phased implementation tasks; Phase 1 should be DB migrations + sdr/ models, Phase 2 generation stages, Phase 3 approval API + dashboard.
