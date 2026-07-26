---
id: "001"
title: Fix BDS-001 Pipeline Schema All Stages
stage: green
date: 2026-07-20
surface: agent
model: claude-fable-5
feature: BDS-001
branch: 001-bds-001-discovery
user: Abdul Hakeem
command: (continuation — resume from context summary)
labels: ["schema-fix","pipeline","database","bds-001","end-to-end"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - BDS-001/backend/src/memory/repositories/business_profile.py
  - BDS-001/backend/src/memory/repositories/decision_maker.py
  - BDS-001/backend/src/memory/repositories/bottleneck.py
  - BDS-001/backend/src/memory/repositories/opportunity.py
  - BDS-001/backend/src/memory/repositories/roi_estimate.py
  - BDS-001/backend/src/workflows/stage_04_research.py
  - BDS-001/backend/src/workflows/stage_06_analysis.py
  - BDS-001/backend/src/workflows/stage_08_opportunities.py
  - BDS-001/backend/src/workflows/stage_10_report.py
  - BDS-001/backend/src/reports/report_builder.py
tests:
  - Manual end-to-end pipeline test: 2 companies, 4 bottlenecks, 2 reports generated in ~46s
---

## Prompt

do not switch model for now reduce stages make fewer with best outcomes and take low tokens and time.

(Continued from previous context: fix the stage 4 failure — 0 business profiles, 0 reports despite pipeline completing)

## Response snapshot

Fixed a cascade of schema mismatches between the repository layer and the actual PostgreSQL schema. The pipeline now runs fully end-to-end producing real markdown reports in ~46 seconds.

Root causes found and fixed:

1. **business_profiles**: `products_services` and `customer_segments` are `text[]` not JSONB; missing `digital_presence_summary NOT NULL`; extra columns `workflow_summary`, `customer_journey_summary` etc. don't exist; `created_at` → `researched_at`. Full rewrite of `BusinessProfileRepository`.

2. **decision_maker_profiles**: `created_at` → `identified_at`; `role_category` enum mismatch (`executive`/`manager` not valid — must be `founder|ceo|owner|director|operations_manager|department_manager|other`). Added `_norm_role_category()` mapper.

3. **bottlenecks**: `created_at` → `identified_at`; `bottleneck_category` enum mismatch (system prompt said `data_entry|scheduling` but DB has `manual_data_entry|repetitive_admin`); `severity` enum has no `critical` value. Added normalization functions.

4. **digital_employee_opportunities**: `value_dimensions` is `text[]` not JSONB (removed `::jsonb` cast); missing `digital_employee_id NOT NULL` (hardcoded `'bds-001'`); `created_at` → `identified_at`; `bottleneck_id or None` was wrong for NOT NULL column.

5. **roi_estimates**: no `qualified_company_id` column in DB; `assumptions` is `text[]` not JSONB; `created_at` → `estimated_at`.

6. **report_builder.py**: `id = ANY(%s)` fails with uuid vs text mismatch — fixed to `ANY(%s::uuid[])` and `id = %s::uuid`.

7. **stage_10_report.py**: `Decimal` not JSON serializable — added `_SafeEncoder`; `"incomplete"` not in `completion_status` enum — changed to `"rework_required"`; missing `import json`.

## Outcome

- Impact: Full BDS-001 pipeline now works end-to-end: 7 candidates → 2 qualified → 2 business profiles → 4 bottlenecks → 2 opportunities+ROI each → 2 PDF-ready markdown reports in ~46 seconds, ~$0.03 cost.
- Tests: Manual pipeline test passed — 2 reports generated (`Ashby: needs_validation 76%`, `Appinventiv: complete 77%`)
- Files: 10 files fixed
- Next prompts: Verify frontend shows real-time updates; verify PDF download endpoint; check WebSocket progress events
- Reflection: All errors were schema mismatches introduced during the stage consolidation refactor — the DB schema had different column names, array types instead of JSONB, and different enum values from what the repo code assumed.

## Evaluation notes (flywheel)

- Failure modes observed: Silent stage failures due to uncaught DB exceptions in asyncio.to_thread; error field stripped from log output; cascade of 10+ distinct schema mismatches all causing silent failures
- Graders run and results (PASS/FAIL): Manual end-to-end test PASS
- Prompt variant (if applicable): null
- Next experiment: Add explicit error logging with traceback in orchestrator stage exception handlers
