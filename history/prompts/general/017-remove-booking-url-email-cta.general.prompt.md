---
id: "017"
title: Remove Booking URL from Cold Email CTA
stage: general
date: 2026-07-22
surface: agent
model: claude-sonnet-4-6
feature: SDR-002
branch: 002-sdr-002-outreach
user: Abdul Hakeem
command: inline request
labels: ["sdr-002","cold-email","cta","outreach"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - SDR-002/backend/sdr/prompts/email-cold.md
  - SDR-002/backend/sdr/stages/stage_04_email.py
tests:
  - none
---

## Prompt

in outreach campaign remove meeting url the email will summarize thier busines, bottleneck and solution and ask the time for meeting via email.

## Response snapshot

Removed `meeting_booking_url` from the cold email stage only (LinkedIn and follow-up sequence stages retain it). Updated `email-cold.md` prompt: removed `{{meeting_booking_url}}` input variable, changed the CTA JSON schema description to "low-friction ask for a meeting time via email reply; no booking links", and updated instruction #5 to ask the prospect to reply with available times rather than clicking a booking link. Removed `Meeting Booking URL: {ctx.meeting_booking_url}` from `_build_user_message()` in `stage_04_email.py`. Model, `PersonalizationContext`, and API contract unchanged.

## Outcome

- ✅ Impact: Cold emails no longer embed a booking URL; CTA now asks prospect to reply with preferred meeting times
- 🧪 Tests: No new tests; existing structural/content validators unaffected (cta field still present, just no URL requirement)
- 📁 Files: 2 files modified
- 🔁 Next prompts: Regenerate a campaign to verify new email CTA format
- 🧠 Reflection: Kept meeting_booking_url in model and other stages (LinkedIn, sequences) since user request was scoped to the cold email only

## Evaluation notes (flywheel)

- Failure modes observed: none
- Graders run and results (PASS/FAIL): n/a
- Prompt variant (if applicable): n/a
- Next experiment (smallest change to try): n/a
