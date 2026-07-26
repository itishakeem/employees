---
id: 017
title: Editable approve email with fixed signature
stage: green
date: 2026-07-25
surface: agent
model: claude-sonnet-5
feature: 002-sdr-002-outreach
branch: 003-technova-os-platform
user: Abdul Hakeem
command: none
labels: ["bug-fix", "sdr-002", "approval-ui", "signature"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
 - frontend/src/components/employees/sdr-002/ApprovalActions.tsx
 - frontend/src/components/employees/sdr-002/MessagePreview.tsx
 - backend/employees/sdr_002/signature.py
 - backend/employees/sdr_002/stages/stage_04_email.py
 - backend/employees/sdr_002/stages/stage_06_sequence.py
 - backend/migrations/011_outreach_campaigns.sql (applied, pre-existing/unmodified)
 - backend/migrations/012_outreach_messages.sql (applied, pre-existing/unmodified)
 - backend/migrations/013_crm_records.sql (applied, pre-existing/unmodified)
 - backend/migrations/014_sdr_knowledge.sql (applied, pre-existing/unmodified)
 - backend/migrations/015_inbound_replies.sql (applied, pre-existing/unmodified)
tests:
 - backend/tests/sdr (existing suite, re-run, 17 passed / 22 skipped)
 - frontend: npx tsc --noEmit -p tsconfig.json (clean, no errors)
---

## Prompt

the BDS agent while performing 10 stages it is only performing 3 while other are skipped. fix it
  and use fast model for response. in SDR while approve section the email should be editable use name
  Abdul Hakeem for best regards and sign is Full stack Ai engineer.

## Response snapshot

Research (background agent) found: the approve UI (ApprovalActions.tsx) already had an edit textarea
but it was hidden behind a click-to-edit toggle — read-only by default. No signature/title field
existed anywhere in the system; the closing ("Best regards...") was entirely hallucinated by the LLM
per email with no name/title ever injected, and only GMAIL_SENDER_NAME=Abdul Hakeem existed (used
solely for the Gmail From: header, never the email body).

Per user's answer to a clarifying question (always-editable textarea + fixed signature block,
recommended option), implemented:
- ApprovalActions.tsx: removed the editMode toggle and separate "Edit"/"Save Edit"/"Cancel" flow;
  textarea is now always rendered for pending messages. "Approve" now checks whether the text was
  changed — if so it POSTs to the /edit endpoint (decision=edited, persisting the change) instead of
  /approve, and the button label switches to "Save & Approve" to reflect that.
- MessagePreview.tsx: the read-only rendered_body preview box now only renders when
  message.approval_status !== "pending", since the editable textarea in ApprovalActions covers that
  case — avoids showing both a read-only and editable copy of the same text simultaneously.
- New backend/employees/sdr_002/signature.py: SENDER_NAME="Abdul Hakeem",
  SENDER_TITLE="Full stack Ai engineer", SIGNATURE_BLOCK = "Best regards,\nAbdul Hakeem\nFull stack Ai
  engineer" as a plain constant (not LLM-generated), per user's choice of deterministic wording over
  prompt-injected variability.
- stage_04_email.py _render_cold_email and stage_06_sequence.py _render_followup both append
  SIGNATURE_BLOCK after the LLM-generated content, so every cold email and every follow-up
  (followup_1, followup_2, breakup) ends with the same fixed sign-off. draft_reply.py (inbound reply
  drafting, a separate feature from the approve section) was intentionally left untouched — out of
  scope for this request.

Also discovered and fixed a blocking issue found while verifying: migrations 011-015 (the entire
SDR-002 schema — outreach_campaigns, outreach_messages, crm_records, etc.) had never been applied to
the local dev DB. Applied them (alongside the BDS-001 fix's migration 016) so the approve endpoints
have tables to operate on at all.

## Outcome

- ✅ Impact: approve section now shows an always-editable email body with no extra click; approving
  edited text is correctly persisted via the /edit endpoint instead of silently discarding edits (a
  latent bug in the old flow, since /approve always passed new_content=None regardless of body
  content). Every outbound SDR-002 email (cold + all 3 follow-ups) now closes with a guaranteed
  "Best regards, Abdul Hakeem, Full stack Ai engineer" block.
- 🧪 Tests: backend/tests/sdr suite re-run clean (17 passed/22 skipped); frontend tsc --noEmit clean;
  ast.parse sanity check on edited Python files.
- 📁 Files: ApprovalActions.tsx and MessagePreview.tsx rewritten; new signature.py; stage_04_email.py
  and stage_06_sequence.py render functions updated; migrations 011-016 applied to local dev DB.
- 🔁 Next prompts: manually exercise the approve flow in the browser (start dev server, generate a
  campaign, edit + approve a message) to confirm the UI behavior end-to-end, since this was verified
  via tsc/pytest only, not a live browser session.
- 🧠 Reflection: found a pre-existing bug while implementing — approve_message endpoint forced
  decision="approved" even when the request body carried edited_content, so any edited text sent
  through /approve was silently dropped. Worked around it on the frontend by routing edited text
  through /edit instead, rather than touching the approval router (smaller diff, same guarantee).

## Evaluation notes (flywheel)

- Failure modes observed: UI/backend contract mismatch (frontend could send edited_content to
  /approve but the backend would never persist it because decision was hardcoded) — a good example of
  a bug that unit tests wouldn't catch since it spans frontend and backend.
- Graders run and results (PASS/FAIL): pytest backend/tests/sdr — PASS; tsc --noEmit — PASS.
- Prompt variant (if applicable): n/a
- Next experiment (smallest change to try): add a frontend/backend contract test (or Playwright e2e)
  that edits a message body and asserts the persisted rendered_body reflects the edit after approval,
  to guard against this class of silent-drop regression in future.
