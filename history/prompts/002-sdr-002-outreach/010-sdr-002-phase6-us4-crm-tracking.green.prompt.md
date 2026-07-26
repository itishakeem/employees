---
id: "010"
title: SDR-002 Phase 6 US4 CRM Tracking
stage: green
date: 2026-07-21
surface: agent
model: claude-sonnet-4-6
feature: SDR-002
branch: 001-bds-001-discovery
user: Abdul Hakeem
command: /sp.implement
labels: ["green", "sdr-002", "phase6", "us4", "crm", "stage_08", "campaign-list"]
links:
  spec: specs/001-bds-001-discovery/001-sdr/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - BDS-001/backend/sdr/prompts/crm-record.md
  - BDS-001/backend/sdr/stages/stage_08_crm.py
  - BDS-001/backend/api/runtime/sdr_orchestrator.py
  - BDS-001/backend/api/routers/outreach.py
  - BDS-001/frontend/src/components/outreach/CampaignCard.tsx
  - BDS-001/frontend/src/app/(dashboard)/outreach/page.tsx
  - BDS-001/frontend/src/app/(dashboard)/outreach/[id]/page.tsx
  - specs/001-bds-001-discovery/001-sdr/tasks.md
tests:
  - T055 — manual end-to-end validation (requires live DB + ANTHROPIC_API_KEY)
---

## Prompt

execute phase 6 from specs\001-bds-001-discovery\001-sdr\tasks.md

## Response snapshot

Executed all 6 Phase 6 tasks (T049–T054). T055 left as manual step.

**crm-record.md (T049)**:
- 3-step system prompt: Step 1 identifies campaign facts from input variables only. Step 2 writes 5-sentence third-person narrative (who, target, solution, output types, confidence score). Step 3 outputs JSON-only `{"outreach_summary": "..."}`. Explicit rules: no fabricated facts, no first-person, plain text only, 80–150 words target (max 250).

**stage_08_crm.py (T050)**:
- `_fetch_campaign_messages()` queries outreach_messages by campaign; `_derive_channels()` maps message_types to distinct send channels. `_build_user_message()` constructs the Claude prompt from PersonalizationContext + messages + outreach_confidence_score.
- Retry loop with prohibited-phrase free validation. Enforces 500-char hard truncation on outreach_summary. `_persist_crm_record()` uses `ON CONFLICT (campaign_id) DO UPDATE` so stage can be re-run safely. Persists: company_name, decision_maker_name/role, channels_used (TEXT[]), message_types_generated (TEXT[]), outreach_summary, approval_status.

**sdr_orchestrator.py (T051)**:
- Added `from sdr.stages.stage_08_crm import generate_crm_record` import.
- Stage 8 inserted between Stage 7 (call_notes) and Stage 9 (score): emits `CampaignProgressEvent(stage="crm", status="running/complete")`.
- Full 9-stage pipeline now complete: validate→extract→gate→email→linkedin→sequence→call_notes→crm→score.

**CRM endpoints (T052)** in `api/routers/outreach.py`:
- `_fetch_crm_record()`: JOIN query that enriches the crm_activity_records row with `company_industry` (from qualified_companies), `decision_maker_linkedin/email` (from decision_maker_profiles), `outreach_confidence_score` (from outreach_campaigns), `approved_messages_count` (subquery COUNT), `follow_up_schedule` (from outreach_sequences.schedule).
- `GET /{campaign_id}/crm`: Returns full enriched record matching `crm-activity-record-output.json` schema.
- `PATCH /{campaign_id}/crm`: Accepts `{response_status?, meeting_booked?}`; dynamic UPDATE with only provided fields; returns updated record.
- `CrmUpdateRequest` Pydantic model for PATCH body.

**CampaignCard.tsx (T053)**:
- Displays company name (truncated), decision maker name, status Badge (color-coded), confidence gauge (colored bar + % text). Links to `/outreach/{id}`. Hover state with border/shadow transition.

**outreach/page.tsx (T054)**:
- TanStack Query with `refetchInterval: 30_000`. Campaign grid using CampaignCard. New Campaign modal with BDR Report ID (UUID text input), tone select, meeting URL input. On submit: `POST /api/outreach/campaigns` → navigate to `/outreach/{campaign_id}`. Pipeline summary bar showing counts for pending_approval/ready_to_send/escalated. Empty state with guidance text.
- Campaign detail page updated: `crm` stage added to PIPELINE_STAGES list.

## Outcome

- ✅ Impact: Phase 6 (US4) complete — CRM records generated for every campaign (stage_08); campaign list page operational; response_status and meeting_booked updatable via PATCH endpoint. Full 9-stage pipeline now implemented end-to-end.
- 🧪 Tests: T055 manual (requires live DB + ANTHROPIC_API_KEY)
- 📁 Files: 8 files created/modified
- 🔁 Next prompts: /sp.implement execute phase 7 from specs\001-bds-001-discovery\001-sdr\tasks.md
- 🧠 Reflection: `_fetch_crm_record()` derives all contract-required optional fields via JOIN rather than storing them redundantly in crm_activity_records — keeps the migration clean. `ON CONFLICT DO UPDATE` on crm_activity_records means the stage can be retried/regenerated without FK violations. The PATCH endpoint builds a dynamic UPDATE using a params list to avoid SQL injection while supporting partial updates cleanly.

## Evaluation notes (flywheel)

- Failure modes observed: `crm_activity_records` table lacks `company_industry`, `decision_maker_email/linkedin`, `outreach_confidence_score`, `approved_messages_count`, `follow_up_schedule` — these are all derived via JOIN in `_fetch_crm_record()` to match the contract schema without changing the migration. Contract required fields verified: id, campaign_id, company_name, channels_used, message_types_generated, outreach_summary, approval_status, send_status, meeting_booked, created_at — all present.
- Graders run and results (PASS/FAIL): File creation verified — PASS. tasks.md T049–T054 marked [x] — PASS. Orchestrator pipeline import and stage insertion verified — PASS.
- Prompt variant (if applicable): n/a
- Next experiment (smallest change to try): Run T055 manual validation; call GET /api/outreach/campaigns/{id}/crm after a full pipeline run; verify all required fields populated and outreach_summary is factual and ≤ 500 chars.
