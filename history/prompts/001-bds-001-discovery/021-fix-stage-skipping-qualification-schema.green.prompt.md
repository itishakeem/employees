---
id: 021
title: Fix stage skipping - qualification schema bug
stage: green
date: 2026-07-25
surface: agent
model: claude-sonnet-5
feature: 001-bds-001-discovery
branch: 003-technova-os-platform
user: Abdul Hakeem
command: none
labels: ["bug-fix", "bds-001", "orchestrator", "migration"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
 - backend/migrations/016_candidate_signal_fields.sql
 - backend/src/memory/repositories/candidate_company.py
 - backend/api/runtime/orchestrator.py
tests:
 - backend/tests/scenarios/qualification_test.py (existing suite, re-run, 4 passed)
 - backend/tests/sdr (existing suite, re-run, 17 passed / 22 skipped, unaffected)
---

## Prompt

the BDS agent while performing 10 stages it is only performing 3 while other are skipped. fix it
  and use fast model for response. in SDR while approve section the email should be editable use name
  Abdul Hakeem for best regards and sign is Full stack Ai engineer.

## Response snapshot

Root cause (found via background investigation agent): migration 009_candidate_companies.sql never
added columns for apparent_industry, apparent_region, size_signal, icp_match_signal, exclusion_flag —
fields Stage 2 (discovery) generates and Stage 3 (qualification) depends on. candidate_company.py's
create_batch/get_pending silently insert/select only the columns that existed, so every candidate
reached the qualification LLM with industry/region blanked out; the strict qualification prompt then
rejected everything, qualified_companies came back empty, and orchestrator.run_discovery's empty-list
branch marked stages 4-10 as literally "skipped" in the UI.

Fix: added migration 016_candidate_signal_fields.sql (ALTER TABLE ADD COLUMN for the 5 missing
fields) and updated candidate_company.py's INSERT/SELECT statements in create_batch, get_pending, and
get_all_for_assignment to carry them through. Applied all pending migrations (011-016) to the local
dev DB — 011-015 (full SDR-002 schema) had also never been applied, which would have blocked the SDR
approve endpoints regardless of code fixes. Verified new columns exist via information_schema query.

Also addressed the secondary cosmetic issue (user confirmed via clarifying question) that stages 5/7/9
(decision_makers, bottlenecks, roi) are intentionally merged into their preceding stage's single LLM
call (a prior session's cost optimization) and jumped straight from "waiting" to "complete" with no
visible "running" state. User chose to keep the merge (cost/latency tradeoff) but wanted the UI to
show each stage running — orchestrator.py now emits `running` immediately before `complete` for all
three paired stage names.

User explicitly declined switching the model ("leave model as-is for now") despite .env currently
running both BDS-001 and SDR-002 on OpenRouter's free `openai/gpt-oss-20b:free` model with no
ANTHROPIC_API_KEY set — flagged as a standing reliability risk but left untouched per user's answer.

## Outcome

- ✅ Impact: Qualification stage now receives real industry/region/size signal per candidate instead
  of blank strings, so legitimate ICP matches are no longer auto-rejected; the 7-stage skip cascade
  triggers only when genuinely zero companies qualify. Stages 5/7/9 now visibly show "Running" before
  "Complete" in the progress UI.
- 🧪 Tests: qualification_test.py (4 passed) and full backend/tests/sdr suite (17 passed, 22 skipped)
  re-run clean after the repository/migration changes; ast.parse sanity check on all edited .py files.
- 📁 Files: new migration 016_candidate_signal_fields.sql; candidate_company.py INSERT/SELECT updated;
  orchestrator.py emits running for 3 paired stage names.
- 🔁 Next prompts: consider switching CLAUDE_MODEL/OPENROUTER_MODEL off the free tier if qualification
  or other JSON-strict stages show further flakiness; consider running an end-to-end assignment against
  the now-migrated DB to confirm qualified companies flow through to a completed report.
- 🧠 Reflection: existing test suite mocked candidate_repo.get_pending directly with fully-populated
  dicts, bypassing the real DB round-trip where the fields were actually being dropped — this class of
  bug (schema/repo column drift) won't be caught by mock-based tests; an integration test against a
  real Postgres instance would have caught it.

## Evaluation notes (flywheel)

- Failure modes observed: silent data loss at the repository layer (INSERT/SELECT column list drift
  from what upstream stages actually produce) with no exception raised — the qualification LLM just
  received impoverished input and made a defensible "reject" call on every candidate.
- Graders run and results (PASS/FAIL): existing pytest suites — PASS.
- Prompt variant (if applicable): n/a
- Next experiment (smallest change to try): add an integration test that round-trips a candidate
  through create_batch → get_pending against a real (or testcontainer) Postgres instance, asserting
  apparent_industry/apparent_region survive the round trip, to catch future column drift.
