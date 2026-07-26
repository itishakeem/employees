---
id: 022
title: Fix qualification missing size signal in LLM prompt
stage: green
date: 2026-07-25
surface: agent
model: claude-sonnet-5
feature: 001-bds-001-discovery
branch: 003-technova-os-platform
user: Abdul Hakeem
command: none
labels: ["bug-fix", "bds-001", "qualification", "docker"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
 - backend/src/workflows/stage_03_qualify.py
tests:
 - direct re-run of qualify_companies() against a real assignment's already-discovered candidates
   (assignment 52cbbfaa-bac5-4d50-a5a8-4308799c9494): 3 of 5 qualified after the fix, vs 0 of 5
   before, with the previously-blocking rejection reason ("company size unknown") no longer occurring
   for in-range candidates.
---

## Prompt

still stopped with new assignment in 3rd stage: 1. Receive Assignment

Complete
2. Company Discovery

Complete
3. Qualification

Complete
4. Business Research

Skipped
5. Decision Makers

Skipped
6. Operational Analysis

Skipped
7. Bottleneck Identification

Skipped
8. AI Opportunities

Skipped
9. ROI Estimation

Skipped
10. Report Compilation

Skipped

(User ran a brand-new assignment against the rebuilt/fixed containers from PHR 021 and hit the exact
same "stages 4-10 skipped" symptom again.)

## Response snapshot

Investigated the new assignment (52cbbfaa-bac5-4d50-a5a8-4308799c9494, created 2026-07-25 02:31) by
querying candidate_companies directly. Confirmed PHR 021's fix DID work — apparent_industry
('education'), apparent_region ('USA'), and size_signal ('10-100 employees (estimated)') were all
correctly populated this time, no longer blank. But all 5 candidates were still rejected, this time
with reason "company size unknown or not within 10-100 employees" — despite the ICP wanting exactly
10-100 employees and the size_signal data clearly indicating that range.

Root cause: a second, independent bug in the same qualification stage. stage_03_qualify.py's
_build user_message (the candidates list comprehension around line 116) only ever sent
company_name/company_domain/apparent_industry/apparent_region/source_title/already_researched to the
qualification LLM — size_signal, icp_match_signal, and exclusion_flag were computed and stored
correctly by Stage 2 and the (now-fixed) repository layer, but silently dropped again at this
prompt-construction step, one layer downstream of PHR 021's fix. The system prompt tells the LLM to
"be strict" about ICP size, industry, and region — but the LLM was never given any size information
at all, so "size unknown" was the only honest answer it could give, and every candidate was rejected
for it.

Fix: added size_signal, icp_match_signal, and exclusion_flag to the per-candidate dict in the
candidates list sent to the LLM. Verified directly (no browser needed) by resetting the failed
assignment's 5 candidate_companies rows back to 'pending' and re-invoking qualify_companies() against
the real ICP (education/USA/10-100 employees, sourced from icp_definitions) — 3 of 5 (Classover,
Campus, Learneo) now qualify correctly; the other 2 (Avocademy, Clever) still legitimately reject on
their own merits.

Rebuilt and restarted the api Docker container so the fix is live. Then, since the stuck assignment's
research_assignments row already carried a stale status='complete' from before the fix (set by the
old empty-qualified-companies branch), reset it back to status='in_progress' and directly invoked
orchestrator._run_company_pipeline() for the 3 now-qualified companies (bypassing a full discovery+
qualification re-run, which orchestrator.run_discovery() doesn't support resuming — it always restarts
from stage 2) to carry this exact assignment through stages 4-10 for real, rather than leaving it in a
confusing complete-but-wrong state or asking the user to start over. Running as a background task
(real Tavily searches + Claude calls per company take several minutes) — completion will be confirmed
in a follow-up.

## Outcome

- ✅ Impact: qualification now receives the size/ICP-match signal it needs to make real go/no-go
  decisions instead of always seeing blank data — the two-layer bug (repository dropping fields, then
  prompt construction dropping them again) is now fully closed. Confirms the earlier fix in PHR 021
  was necessary but not sufficient; this was a second cut of the same underlying class of bug
  (fields getting silently dropped somewhere between discovery and the qualification LLM call).
- 🧪 Tests: direct re-run of qualify_companies() against real DB data — 0/5 qualified before, 3/5
  qualified after, with legitimate per-candidate reasoning this time.
- 📁 Files: backend/src/workflows/stage_03_qualify.py (candidates payload include size_signal/
  icp_match_signal/exclusion_flag). Api Docker image rebuilt and restarted.
- 🔁 Next prompts: confirm the background stage 4-10 run for assignment 52cbbfaa completes cleanly
  (or diagnose any new failure it surfaces) and report back; consider whether qualification's system
  prompt should explicitly instruct the LLM on how to weigh "(estimated)" size signals, now that the
  data is actually present, since that's a prompt-quality question rather than a data-availability bug.
- 🧠 Reflection: this is the second time in two turns that the same visible symptom (all stages after
  qualification skipped) traced back to a field being silently dropped one layer downstream of where
  it was fixed. Worth checking whether ANY other candidate fields (exclusion_flag specifically) are
  used correctly end-to-end, or whether there's a third instance of this pattern waiting to be found —
  a single integration test asserting the full discover -> persist -> qualify round-trip preserves all
  fields would catch this whole class at once instead of one field at a time.

## Evaluation notes (flywheel)

- Failure modes observed: silent field-dropping at a prompt-construction boundary, structurally
  identical to PHR 021's repository-layer bug but one hop further downstream — same failure class,
  different location, both invisible without tracing actual data through the full pipeline.
- Graders run and results (PASS/FAIL): direct qualify_companies() re-run against real assignment data
  — PASS (3/5 qualified with sound reasoning, versus 0/5 before).
- Prompt variant (if applicable): n/a
- Next experiment (smallest change to try): write one integration test that runs discover_companies()
  -> candidate_company repo round-trip -> qualify_companies() against a fixture ICP and asserts the
  qualification LLM's user_message actually contains non-empty size_signal/icp_match_signal for at
  least one candidate — would have caught both PHR 021 and this bug in a single assertion.
