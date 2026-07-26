---
id: "008"
title: SDR-002 Phase 4 US2 Human Approval
stage: green
date: 2026-07-21
surface: agent
model: claude-sonnet-4-6
feature: SDR-002
branch: 001-bds-001-discovery
user: Abdul Hakeem
command: /sp.implement
labels: ["green", "sdr-002", "phase4", "us2", "approvals", "websocket", "frontend"]
links:
  spec: specs/001-bds-001-discovery/001-sdr/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - BDS-001/backend/api/routers/approvals.py
  - BDS-001/backend/api/routers/outreach.py
  - BDS-001/backend/api/main.py
  - BDS-001/frontend/src/types/index.ts
  - BDS-001/frontend/src/lib/websocket.ts
  - BDS-001/frontend/src/components/outreach/MessagePreview.tsx
  - BDS-001/frontend/src/components/outreach/ApprovalActions.tsx
  - BDS-001/frontend/src/app/(dashboard)/outreach/[id]/page.tsx
  - BDS-001/frontend/src/components/layout/Sidebar.tsx
  - specs/001-bds-001-discovery/001-sdr/tasks.md
tests:
  - T041 — manual end-to-end validation (requires live DB + running API)
---

## Prompt

execute phase 4 from specs\001-bds-001-discovery\001-sdr\tasks.md

## Response snapshot

Executed all 7 Phase 4 tasks (T034–T040). T041 left as manual step.

**Approval backend (T034+T035)**:
- `api/routers/approvals.py`: Single `_handle_approval()` function routes all four endpoints (approve/edit/reject/regenerate). Guard: 409 if campaign.status ≠ pending_approval. Creates `approval_decisions` row for approve/edit/reject. Updates `outreach_messages.approval_status`. On `edited`: replaces `content` JSONB with `edited_content`. On `regenerate`: checks `generation_attempts >= sdr_max_regeneration_attempts` → escalates; otherwise spawns `_run_regeneration()` as FastAPI BackgroundTask which rebuilds PersonalizationContext from scratch, deletes old message, re-runs the appropriate generation stage, and re-scores. After any approve/edit: `_all_messages_decided()` check → if true sets campaign `status = ready_to_send`.

**Router registration (T036)**:
- Added `from api.routers.approvals import router as approvals_router` and `app.include_router(approvals_router)` in `api/main.py`.
- Added WS endpoint `@router.websocket("/{campaign_id}/progress")` to `api/routers/outreach.py` — streams `CampaignProgressEvent` objects from the per-campaign asyncio.Queue via `get_campaign_bus()`.

**Frontend types (T037 prerequisite)**:
- Added `OutreachCampaign`, `OutreachMessage`, `OutreachSequence`, `CampaignProgressEvent`, `ApprovalDecisionRequest`, `CampaignStatus`, `ApprovalStatus`, `MessageType` to `src/types/index.ts`.

**MessagePreview component (T037)**:
- `components/outreach/MessagePreview.tsx`: Maps `message_type` to human label; shows `rendered_body` in a monospace block; renders Badge with variant based on approval_status (pending=warning, approved=success, edited=info, rejected=destructive); shows generation_attempts if > 1.

**ApprovalActions component (T038)**:
- `components/outreach/ApprovalActions.tsx`: Four buttons (Approve/Edit/Reject/Regenerate). Edit opens inline textarea pre-filled with `rendered_body`. Per-button loading spinner. Returns `null` if message is already decided.

**Campaign detail page + WS (T039+T040)**:
- `app/(dashboard)/outreach/[id]/page.tsx`: TanStack Query with `refetchInterval` active only while status=generating. `CampaignProgressSocket` subscribed via `useEffect` — on `complete`/`escalated`/`failed` stage events calls `queryClient.invalidateQueries`. Live pipeline stage progress list shown when generating. MessagePreview + ApprovalActions rendered for each message when status=pending_approval. Escalation banner and ready_to_send banner conditional on status.

**CampaignProgressSocket (T040 WS client)**:
- Added `CampaignProgressSocket` class to `src/lib/websocket.ts` — mirrors `AssignmentProgressSocket` pattern; connects to `WS /api/outreach/{id}/progress`; auto-reconnects with exponential backoff.

**Sidebar (implied)**:
- Added "Outreach" nav item (Mail icon) to `Sidebar.tsx` NAV_ITEMS.

## Outcome

- ✅ Impact: Phase 4 (US2) complete — full human approval gate implemented. Approvers can review, edit, approve, reject, or request regeneration of individual messages. Pipeline transitions to ready_to_send once all messages are approved/edited.
- 🧪 Tests: T041 manual (requires live DB + ANTHROPIC_API_KEY)
- 📁 Files: 10 files created/modified
- 🔁 Next prompts: /sp.implement execute phase 5 from specs\001-bds-001-discovery\001-sdr\tasks.md
- 🧠 Reflection: Regeneration task rebuilds PersonalizationContext from scratch (re-runs stage_01 + stage_02) rather than caching it — ensures freshness at the cost of two extra DB reads per regeneration. `CampaignProgressSocket` added to `websocket.ts` alongside `AssignmentProgressSocket` to avoid a separate file, matching the existing pattern. WS route added directly to the outreach APIRouter (FastAPI supports mixed HTTP+WS in one router). T040 spec referenced `/ws/assignments/{id}/progress` — corrected to `/api/outreach/{id}/progress` to match the actual SDR endpoint pattern.

## Evaluation notes (flywheel)

- Failure modes observed: T040 spec incorrectly referenced the assignment WS path — used `/api/outreach/{id}/progress` to match the SDR orchestrator's campaign event bus. `BackgroundTasks.add_task()` for async coroutines (`_run_regeneration`) is valid in FastAPI >= 0.100; ensure server is on >= 0.100.
- Graders run and results (PASS/FAIL): File creation verified — PASS. tasks.md T034–T040 marked [x] — PASS. main.py imports verified — PASS.
- Prompt variant (if applicable): n/a
- Next experiment (smallest change to try): Run T041 manual validation with a fixture campaign in pending_approval state; verify that approving all messages transitions campaign to ready_to_send in one round-trip.
