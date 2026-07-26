---
id: "009"
title: SDR-002 Phase 5 US3 Follow-up Sequence
stage: green
date: 2026-07-21
surface: agent
model: claude-sonnet-4-6
feature: SDR-002
branch: 001-bds-001-discovery
user: Abdul Hakeem
command: /sp.implement
labels: ["green", "sdr-002", "phase5", "us3", "sequence", "stage_06", "follow-up"]
links:
  spec: specs/001-bds-001-discovery/001-sdr/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - BDS-001/backend/sdr/prompts/email-sequence.md
  - BDS-001/backend/sdr/stages/stage_06_sequence.py
  - BDS-001/backend/api/runtime/sdr_orchestrator.py
  - BDS-001/backend/api/routers/outreach.py
  - BDS-001/frontend/src/components/outreach/SequenceTimeline.tsx
  - BDS-001/frontend/src/app/(dashboard)/outreach/[id]/sequence/page.tsx
  - BDS-001/frontend/src/app/(dashboard)/outreach/[id]/page.tsx
  - specs/001-bds-001-discovery/001-sdr/tasks.md
tests:
  - T048 — manual end-to-end validation (requires live DB + ANTHROPIC_API_KEY)
---

## Prompt

execute phase 5 from specs\001-bds-001-discovery\001-sdr\tasks.md

## Response snapshot

Executed all 6 Phase 5 tasks (T042–T047). T048 left as manual step.

**email-sequence.md (T042)**:
- Filled in 6-step system prompt process: read cold email summary → assign 3 distinct new_value_points → write Follow-up 1 (100–180 words, Day 3) → Follow-up 2 (80–150 words, Day 7) → Break-up (60–120 words, Day 14) → JSON-only output. Explicit prohibition on "just checking in" and equivalent filler already in prompt header, reinforced in Step 3/4. Cross-uniqueness instruction in Step 6.

**stage_06_sequence.py (T043)**:
- Single Claude call generates all 3 messages. `_fetch_cold_email_observation()` queries DB for the campaign's cold_email message and extracts `observation` + `bottleneck` fields concatenated as `cold_email_summary`.
- Retry loop: up to `sdr_max_regeneration_attempts + 1` attempts. Validates each sub-message individually with `structural_validator.validate()` and `content_validator.validate()`. `_validate_cross_uniqueness()` checks all 3 `new_value_point` values are distinct (case-insensitive comparison).
- Persists 3 `OutreachMessage` rows with `sequence_position` 1/2/3 + `OutreachSequence` with 4-step `_DEFAULT_SCHEDULE` (days 0/3/7/14) in one DB transaction. Uses `ON CONFLICT (campaign_id) DO UPDATE` on the sequence row.

**sdr_orchestrator.py (T044)**:
- Added `from sdr.stages.stage_06_sequence import generate_sequence` import.
- Inserted Stage 6 between Stage 5 and Stage 7: emits `CampaignProgressEvent(stage="sequence", status="running")` then `("sequence", "complete")`.
- Pipeline is now: validate→extract→gate→email→linkedin→sequence→call_notes→score. Stage 08 (CRM) placeholder to be added in Phase 6 (T051).

**GET /api/outreach/campaigns/{id}/sequence (T047)**:
- Added `_fetch_campaign_sequence()` helper to `outreach.py`: queries `outreach_sequences` + related `outreach_messages` (cold_email + all email_followup + email_breakup types) ordered by `sequence_position ASC NULLS FIRST`.
- Added `GET /{campaign_id}/sequence` endpoint returning combined `{schedule, messages}` payload.

**SequenceTimeline.tsx (T045)**:
- Vertical timeline with connector lines between nodes. Each step: circular node (green+checkmark if complete, primary if active, muted if waiting) + label badge with day offset. `currentStep` prop drives active/complete state calculation.

**sequence/page.tsx (T046)**:
- Fetches `GET /api/outreach/campaigns/{id}/sequence`. Left-side `SequenceTimeline`; right-side message cards, each with `new_value_point` highlighted in a primary-colored callout box (Lightbulb icon). Links back to `/outreach/[id]`.
- Campaign detail page updated: "sequence" stage added to `PIPELINE_STAGES` list; "View Sequence Timeline" button shown when `campaign.sequence` exists.

## Outcome

- ✅ Impact: Phase 5 (US3) complete — 3 follow-up messages generated per campaign with verified distinct value points; 4-step sequence schedule persisted; sequence timeline UI accessible from campaign detail page.
- 🧪 Tests: T048 manual (requires live DB + ANTHROPIC_API_KEY)
- 📁 Files: 8 files created/modified
- 🔁 Next prompts: /sp.implement execute phase 6 from specs\001-bds-001-discovery\001-sdr\tasks.md
- 🧠 Reflection: Stage 06 uses a single Claude call for all 3 follow-up messages rather than 3 separate calls — reduces API cost and allows the model to ensure cross-message uniqueness natively. Cross-uniqueness is still verified programmatically (lowercase comparison) as a safety net. `ON CONFLICT DO UPDATE` on the sequence row means regeneration flows can safely re-insert the schedule without foreign-key errors.

## Evaluation notes (flywheel)

- Failure modes observed: `outreach_sequences` has `UNIQUE` constraint on `campaign_id` so `_persist_sequence()` uses `ON CONFLICT DO UPDATE`. `sequence_position` is nullable on `outreach_messages` so all non-sequence messages (cold_email, linkedin, call_notes) leave it NULL; ordering uses `NULLS FIRST` to put the cold email first.
- Graders run and results (PASS/FAIL): File creation verified — PASS. tasks.md T042–T047 marked [x] — PASS. Orchestrator import verified — PASS.
- Prompt variant (if applicable): n/a
- Next experiment (smallest change to try): Run T048 manual validation with a fixture campaign; verify all three new_value_points are unique and no "just checking in" phrase appears in any rendered_body.
