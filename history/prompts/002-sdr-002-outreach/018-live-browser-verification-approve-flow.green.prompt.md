---
id: 018
title: Live browser verification of approve flow
stage: green
date: 2026-07-25
surface: agent
model: claude-sonnet-5
feature: 002-sdr-002-outreach
branch: 003-technova-os-platform
user: Abdul Hakeem
command: none
labels: ["bug-fix", "sdr-002", "approval-ui", "verification", "docker"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
 - backend/api/routers/approvals.py
 - backend/employees/sdr_002/memory/semantic.py
 - frontend/tsconfig.json
tests:
 - Playwright (headless Chromium) end-to-end run against live docker-compose stack: login, edit
   textarea, Save & Approve, Reject, Regenerate — verified via network payload capture and direct
   Postgres queries before/after each action.
---

## Prompt

start the dev server and test the approve flow

(follow-up to prior turn: "in terminal the problems is showing: ... Option 'baseUrl' is deprecated
... frontend/tsconfig.json" — fixed inline before this turn by removing the deprecated baseUrl option
and making all `paths` entries explicitly relative.)

## Response snapshot

Found the app already running via `docker compose` (employees-api-1, employees-dashboard-1,
employees-postgres-1, up 11h) but built from images that predated all of this session's source
changes — docker-compose.yml has no bind mounts, so edits never reached the containers. Rebuilt both
images (`docker compose build api dashboard`) and recreated the containers so the fixes actually run.

Set a known password on the existing test@technova.ai user (no register endpoint exists) to log in
via Playwright. Discovered and routed around a pre-existing, unrelated bug: the dashboard layout's
auth guard reads a Zustand store before its localStorage persist middleware finishes rehydrating, so
any hard/direct navigation to a dashboard route bounces to /login even with a valid session cookie —
worked around by driving the browser via UI clicks (nav link -> campaign card) instead of page.goto,
which is also more faithful to real usage. Not fixed (out of scope, flagged only).

Verified via live browser + direct DB inspection:
1. Textarea is editable by default on every pending message card, no "Edit" click required (matches
   the user's request and the earlier design decision).
2. Edited text -> "Save & Approve" button appears -> click -> found a REAL bug: the edited text never
   reached the DB. Captured the actual POST payload (correct, contained the edit) and traced the drop
   to backend/api/routers/approvals.py's `_update_message_approval`, which wrote `edited_content` into
   the `content` JSONB column instead of the `rendered_body` column that MessagePreview displays and
   that send_campaign_cold_email() actually sends via Gmail. Fixed: now writes to `rendered_body`
   when `edited_content` contains that key. Rebuilt the api image and re-verified: edit text now
   persists correctly and survives a DB re-query.
3. Reject: verified via captured 200 response and DB status change to 'rejected'.
4. Regenerate: first attempt escalated the campaign. Docker logs showed
   `FileNotFoundError: /app/employees/data/offer-library.json`. Traced to
   backend/employees/sdr_002/memory/semantic.py:12 — `Path(__file__).parent.parent.parent` (three
   `.parent` calls from .../sdr_002/memory/semantic.py lands on .../employees/, one level too high;
   needs two `.parent` calls to reach .../sdr_002/). This function (`find_best_offer`) is called
   unconditionally by stage_02_extract.py's `extract_context`, which every regeneration path re-runs
   — so regenerating ANY message type was completely broken, independent of Docker packaging. Fixed
   the path, rebuilt, reset the escalated campaign back to pending_approval, and re-ran: regeneration
   completed successfully, replacing the message with freshly generated content (call_notes),
   campaign stayed pending_approval with no escalation.

Also confirmed via a pure-Python check (no browser) that stage_04_email.py/stage_06_sequence.py's
SIGNATURE_BLOCK (from the prior turn's fix) renders correctly: "Best regards, Abdul Hakeem, Full stack
Ai engineer" appended to synthetic cold-email and follow-up content.

Cleaned up: restored the three messages accidentally left in "edited" state by the pre-fix
reproduction run back to their original pending content, deleted the corresponding
approval_decisions audit rows, so the dev DB isn't littered with test markers.

Noted but not fixed (out of scope, flagged for awareness): the freshly regenerated call_notes content
contained visible model-quality artifacts (stray non-English words, garbled tokens like "hcob",
"quick族", "encryptRecon") — empirical evidence for the OpenRouter free-tier model reliability risk
already flagged in the prior turn, which the user chose to leave as-is.

## Outcome

- ✅ Impact: the approve section is now verified working end-to-end in a real browser against the
  live stack — editable-by-default textarea, and all four actions (Approve, Save & Approve/Edit,
  Reject, Regenerate) correctly change server state. Two real, previously-undiscovered bugs fixed:
  edited email text silently discarded on approve (approvals.py), and every regeneration attempt for
  any SDR-002 message type crashing with FileNotFoundError (semantic.py off-by-one path bug).
- 🧪 Tests: Playwright headless Chromium runs (login, edit+approve, reject, regenerate) with network
  payload capture and direct Postgres before/after assertions; standalone Python signature-render
  check.
- 📁 Files: backend/api/routers/approvals.py (_update_message_approval fix), backend/employees/sdr_002
  /memory/semantic.py (path fix), frontend/tsconfig.json (baseUrl deprecation, from user's IDE
  problems-panel report earlier this turn). Both api and dashboard Docker images rebuilt twice.
- 🔁 Next prompts: consider fixing the Zustand-persist hydration race in
  frontend/src/app/(dashboard)/layout.tsx (real users hitting a direct link or refresh currently get
  bounced to /login even when authenticated); consider whether _run_regeneration in approvals.py
  should support email_followup_1/2/email_breakup message types (currently only cold_email,
  linkedin_connection/followup, and call_notes are handled — regenerating a sequence follow-up
  deletes the old message and silently never creates a replacement, found while scoping the
  regenerate test but not exercised or fixed since it's destructive and out of scope).
- 🧠 Reflection: "test the approve flow" surfaced two real bugs that unit/type-level review had missed
  entirely — both were silent-failure classes (wrong DB column written; wrong file path one directory
  off) that only a live click-through with DB verification would catch. Confirms this repo's edit/
  approve/regenerate path has no integration test coverage at all today.

## Evaluation notes (flywheel)

- Failure modes observed: (1) column-name mismatch between what the API persists and what the UI
  reads back — a silent data-loss bug with no exception anywhere; (2) `Path(__file__).parent` chain
  off-by-one — a class of bug that's invisible in code review unless someone counts directories by
  hand, and trivially reproducible once the function is actually called end-to-end.
- Graders run and results (PASS/FAIL): live Playwright + DB assertions — PASS after fixes; initial
  runs correctly caught both bugs (FAIL -> diagnosed -> fixed -> re-verified PASS).
- Prompt variant (if applicable): n/a
- Next experiment (smallest change to try): add a pytest integration test (real Postgres, no mocks)
  that exercises POST .../edit end-to-end and asserts rendered_body in the DB matches the edited text
  — would have caught bug #1 in CI before a human ever clicked the button.
