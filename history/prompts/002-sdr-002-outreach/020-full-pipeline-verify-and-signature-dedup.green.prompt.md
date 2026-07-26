---
id: 020
title: Full pipeline verify and signature dedup
stage: green
date: 2026-07-26
surface: agent
model: claude-opus-4-8
feature: 002-sdr-002-outreach
branch: 003-technova-os-platform
user: Abdul Hakeem
command: none
labels: ["verification", "bug-fix", "sdr-002", "signature", "error-handling"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
 - backend/employees/sdr_002/signature.py
 - backend/employees/sdr_002/stages/stage_04_email.py
 - backend/employees/sdr_002/stages/stage_05_linkedin.py
 - backend/employees/sdr_002/stages/stage_06_sequence.py
 - backend/employees/sdr_002/stages/stage_07_call_notes.py
 - backend/employees/sdr_002/stages/stage_08_crm.py
tests:
 - Live SDR campaign via API (Precedent Developments BDR) → pending_approval, all 7 message types,
   confidence 90, sequence + CRM record created
 - pytest backend/tests (112 passed, 46 skipped)
---

## Prompt

once again check BDS and SDR. if BDS working and passing 10 stages then it is done, and SDR creating
complete campaign and whole pipeline is working. then it is done. if something is stucking or breaking
then fix it also check for error handling. now two FTEs should work smoothly without any bug or breaks.
leave docker for now just run at local server without docker.

## Response snapshot

Created an outreach campaign from a completed BDR report against the local server and monitored the
full SDR pipeline. It completed end-to-end to status=pending_approval with all 7 message types
(cold_email, linkedin_connection, linkedin_followup, email_followup_1/2, email_breakup, call_notes),
confidence 90, plus a follow-up sequence and CRM activity record. No escalations, no breaks — the
per-stage retry loops re-prompted through the free model's intermittency (slow: ~15-20 min total on
openai/gpt-oss-20b:free, but correct).

Found and fixed a real polish bug: the rendered cold email had a DOUBLED sign-off —
"Best regards,\n\nBest regards,\nAbdul Hakeem\nFull stack Ai engineer" — because the LLM's `closing`
field already contained "Best regards," and the fixed SIGNATURE_BLOCK (added in PHR 017) appended it
again. Added strip_trailing_signoff() in signature.py (regex matching salutation-only lines like
"Best regards,", "Kind regards", "Thanks," etc.) and applied it in _render_cold_email and
_render_followup before appending the fixed block. Unit-tested it does NOT over-strip real sentences
(e.g. "Our best solution reduces errors by 90%." is preserved). Verified against the actual stored
cold-email content: sign-off now renders cleanly once.

Error-handling consistency: swapped all five SDR generation stages (4-8) from
json.loads(strip_json_fences(raw)) to the tolerant extract_json(raw) (added to the shared client this
session). They already retry on JSONDecodeError, so this strictly improves first-try parse success on
prose-wrapped output with no behaviour change on the happy path.

## Outcome

- ✅ Impact: SDR-002 produces a complete campaign end-to-end and every outbound email now closes with
  a single clean "Best regards, Abdul Hakeem, Full stack Ai engineer" block. All generation stages use
  tolerant JSON parsing.
- 🧪 Tests: 112 passed / 46 skipped; live campaign reached pending_approval with all 7 messages.
- 📁 Files: signature.py (strip_trailing_signoff); stage_04/05/06/07/08 (extract_json + signature dedup
  in the two render functions).
- 🔁 Next prompts: the doubled sign-off only affected NEW campaigns going forward; already-generated
  campaigns keep their stored rendered_body (edit via the approve UI if needed). Free-model latency for
  a full campaign is ~15-20 min — a faster paid model would make this snappier (user's standing call).
- 🧠 Reflection: the signature dedup is the kind of bug only visible by reading the actual rendered
  output tail, not by checking that "a signature exists" — verifying the concrete artifact caught it.

## Evaluation notes (flywheel)

- Failure modes observed: fixed signature block duplicating a model-written sign-off; SDR stages using
  a fence-only parser that would miss prose-wrapped JSON (mitigated by their retry loops, now improved).
- Graders run and results (PASS/FAIL): pytest PASS; live full-pipeline campaign PASS (pending_approval,
  7 messages); signature render PASS (single clean sign-off).
- Prompt variant (if applicable): n/a
- Next experiment (smallest change to try): assert on rendered_body sign-off shape in a unit test so a
  future prompt/template change can't silently reintroduce a doubled or missing signature.
