---
id: "006"
title: SDR-002 Phase 2 Foundational Execution
stage: green
date: 2026-07-21
surface: agent
model: claude-sonnet-4-6
feature: SDR-002
branch: 002-sdr-002-outreach
user: Abdul Hakeem
command: /sp.implement
labels: ["green", "sdr-002", "phase2", "migrations", "models", "validation", "scoring", "memory"]
links:
  spec: specs/001-bds-001-discovery/001-sdr/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - BDS-001/backend/migrations/011_outreach_campaigns.sql
  - BDS-001/backend/migrations/012_outreach_messages.sql
  - BDS-001/backend/migrations/013_crm_records.sql
  - BDS-001/backend/sdr/models/personalization.py
  - BDS-001/backend/sdr/models/campaign.py
  - BDS-001/backend/sdr/models/message.py
  - BDS-001/backend/sdr/memory/working.py
  - BDS-001/backend/sdr/memory/episodic.py
  - BDS-001/backend/sdr/memory/semantic.py
  - BDS-001/backend/sdr/scoring/outreach_confidence.py
  - BDS-001/backend/sdr/validation/structural.py
  - BDS-001/backend/sdr/validation/content.py
  - specs/001-bds-001-discovery/001-sdr/tasks.md
tests:
  - n/a (phase 2 — unit tests in Phase 7)
---

## Prompt

/sp.implement execute phase 2 from specs\001-bds-001-discovery\001-sdr\tasks.md

## Response snapshot

Executed Phase 2 (Foundational) — T006–T018. T009 (apply migrations) left open as a manual DB step.

**Migrations (T006–T008)**:
- `011_outreach_campaigns.sql`: `outreach_campaigns` + `outreach_sequences` tables, dedup + status indexes, auto-update trigger
- `012_outreach_messages.sql`: `outreach_messages` + `approval_decisions` tables, campaign/type + approval-status indexes, auto-update trigger
- `013_crm_records.sql`: `crm_activity_records` table, company+date index, auto-update trigger
- Corrected task descriptions from 009/010/011 → 011/012/013 (BDS-001 already uses 009/010)
- FK table names verified against existing migrations: `business_discovery_reports`, `qualified_companies`, `decision_maker_profiles`

**T009** (apply migrations): psql not in PATH — left as `[ ]` manual step with explicit commands noted in tasks.md.

**Python models (T010–T012) [P]**:
- `personalization.py`: `PersonalizationContext` dataclass, invariant documented (BDR-sourced only)
- `campaign.py`: `OutreachCampaign` + `CampaignStatus(StrEnum)` + `OutreachSequence` + `SequenceStep` dataclasses
- `message.py`: `OutreachMessage` + `MessageType` + `MessageChannel` + `ApprovalStatus` + `ApprovalDecisionType` + `ApprovalDecision` dataclasses

**Memory layer (T013–T015) [P]**:
- `working.py`: module-level dict keyed by `campaign_id`; `set/get/get_all/clear` functions
- `episodic.py`: `find_recent_campaign()` asyncpg query with configurable `window_days`; handles nullable `decision_maker_id`
- `semantic.py`: reads `data/offer-library.json`; lazy-loads; keyword-overlap scorer via `_tokenize()`; `reload()` for tests

**Scoring (T016) [P]**:
- `outreach_confidence.py`: `ConfidenceBreakdown` dataclass; four sub-scorers (`_score_bdr_quality`, `_score_personalization_depth`, `_score_offer_match`, `_score_decision_maker_clarity`); `compute()` entry point; `as_dict()` for DB storage

**Validation (T017–T018) [P]**:
- `structural.py`: Pydantic models per message_type (`ColdEmailContent`, `LinkedInShortContent`, `EmailFollowupContent`, `CallNotesContent`); `validate()` raises `StructuralValidationError`; `EmailFollowupContent` has model_validator enforcing non-empty `new_value_point`
- `content.py`: 10 compiled regex patterns; `validate()` raises `ContentValidationError`; enforces LinkedIn 300-char limit; enforces `new_value_point` non-empty for follow-up types

All tasks marked [x] in tasks.md except T009 (manual).

## Outcome

- ✅ Impact: Phase 2 complete — DB schema defined (011/012/013), all Python base models and utilities implemented; Phase 3 (US1 generation stages) can now begin.
- 🧪 Tests: n/a (unit tests planned in Phase 7 T060–T062)
- 📁 Files: 12 new files created; tasks.md updated
- 🔁 Next prompts: /sp.implement execute phase 3 from specs\001-bds-001-discovery\001-sdr\tasks.md
- 🧠 Reflection: Used dataclasses instead of Pydantic for domain models (Pydantic reserved for validation layer only). `episodic.py` uses asyncpg directly — will require connection injection in orchestrator. `semantic.py` lazy-loads from disk — `reload()` added for test isolation.

## Evaluation notes (flywheel)

- Failure modes observed: psql unavailable in environment — T009 cannot be auto-applied; migration numbering corrected (009/010 occupied by BDS-001). dataclass `__future__.annotations` required for Python 3.12 `X | Y` union syntax in older contexts.
- Graders run and results (PASS/FAIL): Files verified by creation — PASS. tasks.md edits verified — PASS.
- Prompt variant (if applicable): n/a
- Next experiment (smallest change to try): Begin Phase 3 (T019–T033) — US1 pipeline stages and API router.
