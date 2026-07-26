---
id: 022
title: Email-only campaign with controls and auto-send
stage: green
date: 2026-07-26
surface: agent
model: claude-opus-4-8
feature: 002-sdr-002-outreach
branch: 003-technova-os-platform
user: Abdul Hakeem
command: none
labels: ["feature", "sdr-002", "email-sequence", "scheduler", "campaign-controls"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
 - backend/migrations/017_email_only_sequence_and_controls.sql
 - backend/employees/sdr_002/runtime/orchestrator.py
 - backend/employees/sdr_002/stages/stage_06_sequence.py
 - backend/employees/sdr_002/prompts/email-sequence.md
 - backend/employees/sdr_002/tools/send_outreach_email.py
 - backend/api/routers/approvals.py
 - backend/api/routers/outreach.py
 - backend/api/scheduler/sequence_sender.py
 - backend/api/main.py
 - frontend/src/app/(dashboard)/outreach/[id]/page.tsx
 - frontend/src/components/employees/sdr-002/CampaignCard.tsx
 - frontend/src/types/index.ts
 - frontend/src/lib/api.ts
tests:
 - pytest backend/tests (112 passed, 46 skipped); frontend tsc --noEmit clean
 - Live: campaign generates exactly 3 emails; cold approve → active+send; follow-up scheduler
   day3/7/pause/no-reply logic (5 scenarios); pause/resume/delete endpoints; regenerate follow-ups
---

## Prompt

camapaign should generate only emails nothing anything else when approved it should auto send to
client generate only 3 emails where cold email will be first which discuss thier problem and solution
offer. if no reply then remaining two emails will be follow up emails. also give campaign control
where user can delete campaign resume campaign. if 1 email is approved while other are remaining then
it should be sent. also regenrate should functional.

## Response snapshot

Clarified 3 decisions first (follow-up timing = day 3 & 7; resume = pause/resume auto-sends; delete =
hard delete), then implemented the SDR-002 redesign as email-only.

Generation (3 emails only): orchestrator dropped LinkedIn (stage 5) and call notes (stage 7);
stage_06_sequence reduced from 3 follow-ups (incl. breakup) to 2 (email_followup_1 day3,
email_followup_2 day7); email-sequence.md prompt updated to two follow-ups. CRM record + confidence
score stages kept (internal plumbing, not sent). Cold email prompt already frames problem + solution.

Per-message auto-send: approvals.py now sends the COLD email immediately on approval (independent of
the follow-ups) and sets campaign 'active'; approving a follow-up just marks it eligible. send_outreach
_email records the cold email's sent_at (anchor) + gmail_message_id and flips the campaign to active on
actual delivery. The old "wait for ALL messages then send" gate is gone.

Follow-up auto-send: new api/scheduler/sequence_sender.py (registered every 30 min) sends approved,
unsent follow-ups whose day (cold sent_at + 3/7) has arrived, only for active + non-paused campaigns
with NO inbound reply, as replies in the original Gmail thread. Strips the internal
"[New Value Point: …]" annotation and Subject header from the body before sending. Marks campaigns
completed when done or replied.

Campaign controls: DELETE /api/outreach/{id} (hard delete, cascades to messages/sequence/CRM/replies);
POST .../pause and .../resume toggling a new paused flag. Frontend campaign page got Pause/Resume +
Delete (with confirm) buttons, a Paused badge, per-message Sent / "Scheduled (if no reply)" badges,
and approval actions now available while 'active' (not just pending_approval) for unsent messages.

Regenerate: rewritten to support the new set — cold_email regenerates just the cold email; a follow-up
regenerates BOTH follow-ups (shared context + distinctness). Removed the linkedin/call_notes branches.

Migration 017 added outreach_messages.send_status/sent_at/gmail_message_id, outreach_campaigns.paused,
and expanded the status CHECK to include active/completed.

Verified live end-to-end: campaign generated exactly cold_email + email_followup_1 + email_followup_2;
approving the cold email returned status=active with follow-ups still pending; the follow-up scheduler's
candidate/due logic passed 5 scenarios (both due at 8d; paused → none; reply → none; 4d → only f1;
1d → none); pause/resume/delete endpoints returned correct results and delete cascaded to 0 rows in all
child tables; regenerating a follow-up replaced both follow-ups with new IDs and returned to
pending_approval without duplicates.

## Outcome

- ✅ Impact: SDR-002 is now an email-only, 3-email sequence employee: cold email auto-sends on approval,
  two follow-ups auto-send on day 3/7 only if the prospect hasn't replied, each email is approved/sent
  independently, and campaigns can be paused, resumed, and deleted. Regenerate works for cold email and
  follow-ups.
- 🧪 Tests: 112 passed / 46 skipped; tsc clean; live API verification of generation, approval→send,
  scheduler logic (5 scenarios), controls, and regenerate.
- 📁 Files: migration 017; orchestrator, stage_06, sequence prompt, send tool, approvals router,
  outreach router, new sequence_sender scheduler, main.py; frontend campaign page, CampaignCard, types,
  api client.
- 🔁 Next prompts: a real Gmail send of the cold email needs a decision maker with a valid
  public_contact_info (test companies often lack one — send is skipped gracefully); could add a
  recipient-override field on campaign creation. Follow-up cadence (day 3/7) is currently fixed in code;
  could expose it in campaign_settings later.
- 🧠 Reflection: the trickiest correctness point was that follow-up rendered_body carries an internal
  "[New Value Point]" annotation for the reviewer — sending it verbatim would leak strategy notes to the
  prospect, so the scheduler strips it (and the Subject header) at send time while still honouring
  reviewer edits to the body.

## Evaluation notes (flywheel)

- Failure modes observed: none new; guarded against leaking the internal value-point annotation to
  prospects, and against sending follow-ups for campaigns whose cold email never actually delivered
  (scheduler anchors on cold sent_at, which is only set on real send).
- Graders run and results (PASS/FAIL): pytest PASS; tsc PASS; live scheduler-logic scenarios PASS (5/5);
  control endpoints PASS; regenerate PASS.
- Prompt variant (if applicable): n/a
- Next experiment (smallest change to try): a pytest integration test for send_due_followups() using a
  fake Gmail send + backdated cold sent_at, asserting only-due + no-reply + not-paused messages are sent
  and marked, so the scheduler stays correct under future edits.
