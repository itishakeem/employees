# Tasks: SDR-002 Sales Development Representative

**Input**: Design documents from `specs/001-bds-001-discovery/001-sdr/`
**Branch**: `002-sdr-002-outreach`
**Prerequisites**: plan.md ✅ | spec.md ✅ | research.md ✅ | data-model.md ✅ | contracts/ ✅

## Format: `[ID] [P?] [Story?] Description`

- **[P]**: Can run in parallel (different files, no shared dependencies)
- **[Story]**: User story this task belongs to (US1–US4)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Create the SDR-002 module skeleton and shared scaffolding before any implementation begins.

- [x] T001 Create `sdr/` module skeleton per plan.md — all directories (`stages/`, `prompts/`, `models/`, `scoring/`, `validation/`, `memory/`, `tools/`) with `__init__.py` files
- [x] T002 [P] Add SDR-002 environment variables to `.env.example` and `config.py` — `SDR_CONFIDENCE_THRESHOLD=65`, `SDR_GENERATION_MODEL`, `SDR_MAX_REGENERATION_ATTEMPTS=2`, `SDR_DUPLICATE_WINDOW_DAYS=90`, `SDR_MEETING_BOOKING_URL`
- [x] T003 [P] Create `tests/sdr/` directory structure with `unit/`, `scenarios/`, `contract/` subdirectories and `__init__.py` placeholder files
- [x] T004 [P] Create `sdr/prompts/` placeholder files with section headers only — `email-cold.md`, `linkedin-connection.md`, `linkedin-followup.md`, `email-sequence.md`, `call-notes.md`, `crm-record.md`
- [x] T005 [P] Create `config/offer-library.json` placeholder with schema stub (empty `offers` array) for TechNova Offer Library — to be populated by the Sales team before go-live

**Checkpoint**: SDR-002 module skeleton exists; environment variables documented; test directories ready.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Database migrations, base models, shared utilities. MUST complete before any user story phase begins.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

- [x] T006 Create `migrations/011_outreach_campaigns.sql` — `outreach_campaigns` table (id, bdr_report_id FK, company_id FK, decision_maker_id FK nullable, campaign_settings JSONB, status TEXT, outreach_confidence_score INTEGER, escalation_reason TEXT, created_at/updated_at TIMESTAMPTZ, created_by FK) + `outreach_sequences` table (id, campaign_id UNIQUE FK, schedule JSONB, current_step INTEGER, created_at) + index on `(bdr_report_id, decision_maker_id, created_at DESC)`
- [x] T007 Create `migrations/012_outreach_messages.sql` — `outreach_messages` table (id, campaign_id FK ON DELETE CASCADE, message_type TEXT, channel TEXT, sequence_position INTEGER nullable, content JSONB, rendered_body TEXT, approval_status TEXT DEFAULT 'pending', outreach_confidence_score INTEGER, generation_attempts INTEGER DEFAULT 1, created_at/updated_at TIMESTAMPTZ) + `approval_decisions` table (id, message_id FK ON DELETE CASCADE, decision TEXT, edited_content JSONB nullable, decided_by FK, decided_at TIMESTAMPTZ, notes TEXT) + index on `(campaign_id, message_type)`
- [x] T008 Create `migrations/013_crm_records.sql` — `crm_activity_records` table (id, campaign_id UNIQUE FK ON DELETE CASCADE, company_name TEXT, decision_maker_name TEXT nullable, decision_maker_role TEXT nullable, channels_used TEXT[], message_types_generated TEXT[], outreach_summary TEXT, approval_status TEXT, send_status TEXT DEFAULT 'pending', response_status TEXT nullable, meeting_booked BOOLEAN DEFAULT false, created_at/updated_at TIMESTAMPTZ) + index on `(campaign_id)` and `(company_name, created_at DESC)`
- [ ] T009 Apply all three migrations in order against `$DATABASE_URL` per `quickstart.md` Step 1; verify tables exist using `\dt outreach_*` and `\dt crm_activity_records` ⚠️ MANUAL STEP — run `psql $DATABASE_URL -f BDS-001/backend/migrations/011_outreach_campaigns.sql && psql $DATABASE_URL -f BDS-001/backend/migrations/012_outreach_messages.sql && psql $DATABASE_URL -f BDS-001/backend/migrations/013_crm_records.sql`
- [x] T010 [P] Implement `PersonalizationContext` dataclass in `sdr/models/personalization.py` — all fields per `data-model.md §6`; docstring invariant: every field must be BDR-sourced or `None`; no inferred values
- [x] T011 [P] Implement `OutreachCampaign`, `CampaignStatus` enum, and `OutreachSequence` models in `sdr/models/campaign.py` — dataclass models matching `011` migration schema; status values: `draft | generating | pending_approval | ready_to_send | escalated | rejected`
- [x] T012 [P] Implement `OutreachMessage`, `MessageType`, `ApprovalStatus`, and `ApprovalDecision` models in `sdr/models/message.py` — dataclass models matching `012` migration schema; `MessageType` enum: `cold_email | linkedin_connection | linkedin_followup | email_followup_1 | email_followup_2 | email_breakup | call_notes`
- [x] T013 [P] Implement `sdr/memory/working.py` — per-campaign in-process context dict with `set(key, value)`, `get(key)`, `get_all()`, and `clear()` functions; keyed by `campaign_id`
- [x] T014 [P] Implement `sdr/memory/episodic.py` — PostgreSQL queries for: (1) duplicate detection: SELECT campaign matching `(bdr_report_id, decision_maker_id)` within `SDR_DUPLICATE_WINDOW_DAYS` rolling window; (2) prior outreach summary for a given company
- [x] T015 [P] Implement `sdr/memory/semantic.py` — offer library lookup: read `data/offer-library.json`; return best-match offer for a given `industry` + `bottleneck` string using simple keyword overlap scoring
- [x] T016 [P] Implement `sdr/scoring/outreach_confidence.py` — 4-factor scorer returning `ConfidenceBreakdown` with `total` (0–100) and per-factor breakdown: BDR Quality (30 pts), Personalization Depth (30 pts), Offer Match (25 pts), Decision Maker Clarity (15 pts)
- [x] T017 [P] Implement `sdr/validation/structural.py` — pydantic-based required-field validator per `message_type`; raise `StructuralValidationError` listing missing fields; content schemas from `data-model.md §2`
- [x] T018 [P] Implement `sdr/validation/content.py` — prohibited-phrase regex list; raise `ContentValidationError` with matched phrase; also validate `new_value_point` field is non-empty for follow-up message types

**Checkpoint**: All three migrations applied; all base models and utilities implemented; ready to begin user story phases.

---

## Phase 3: User Story 1 — Outreach Generation from Discovery Report (Priority: P1) 🎯 MVP

**Goal**: Given a complete BDR above confidence threshold, produce cold email + LinkedIn connection + LinkedIn follow-up + call preparation notes in `pending_approval` state.

**Independent Test**: Provide a fixture BDR (all fields populated, confidence 0.8); call `POST /api/outreach/campaigns`; poll `GET /api/outreach/campaigns/{id}` until `status = pending_approval`; verify `messages` array contains `cold_email`, `linkedin_connection`, `linkedin_followup`, `call_notes` messages, each with all required `content` fields; verify `outreach_confidence_score` is set.

- [x] T019 [P] [US1] Implement `sdr/stages/stage_01_validate.py` — fetch BDR + related entities from DB; validate required sections (company, business_profile, bottlenecks, opportunities, confidence_score); raise `BDRValidationError` with missing fields if any are absent
- [x] T020 [P] [US1] Implement `sdr/stages/stage_02_extract.py` — populate `PersonalizationContext` from validated BDR data dict; set `None` for any field without a BDR source; use `semantic.find_best_offer()` for offer matching; log None fields
- [x] T021 [P] [US1] Implement `sdr/stages/stage_03_gate.py` — evaluate all 5 gateway conditions and all 6 escalation triggers per `spec.md FR-005/FR-006`; raise `EscalationRequired(reason=..., trigger=...)` on failure; never silently continue
- [x] T022 [P] [US1] Write `sdr/prompts/email-cold.md` — filled system prompt body (§ Instructions) with observe-first generation process, tone adaptation, and JSON-only output instruction
- [x] T023 [P] [US1] Write `sdr/prompts/linkedin-connection.md` — filled system prompt body with connection-request-specific instructions (not a pitch; 300 char limit enforced)
- [x] T024 [P] [US1] Write `sdr/prompts/linkedin-followup.md` — filled system prompt body with new-value-only rule, filler-phrase prohibition, and 500 char limit
- [x] T025 [P] [US1] Write `sdr/prompts/call-notes.md` — filled system prompt body with AE-focused structured notes generation process
- [x] T026 [P] [US1] Implement `sdr/stages/stage_04_email.py` — invoke `SDRClaudeClient` with `email-cold.md`; validate with `structural.py` + `content.py`; retry with error injection; persist `OutreachMessage` (cold_email) to DB
- [x] T027 [P] [US1] Implement `sdr/stages/stage_05_linkedin.py` — generate `linkedin_connection` then `linkedin_followup` (with connection body as prior context); validate both; persist both rows
- [x] T028 [P] [US1] Implement `sdr/stages/stage_07_call_notes.py` — invoke `SDRClaudeClient` with `call-notes.md`; validate with `structural.py`; persist `OutreachMessage` (call_notes)
- [x] T029 [P] [US1] Implement `sdr/stages/stage_09_score.py` — compute 4-factor score; UPDATE `outreach_campaigns` (score + breakdown + `status = pending_approval`); clear `working.py` for campaign
- [x] T030 [US1] Implement `api/runtime/sdr_orchestrator.py` — `run_outreach()` async pipeline: stage_01 → 02 → 03 → 04 → 05 → 07 → 09; `CampaignProgressEvent` emitted after each stage; `EscalationRequired` → DB escalated + event; generic errors → failed event
- [x] T031 [US1] Implement `api/routers/outreach.py` — `POST /api/outreach/campaigns` (duplicate check → create row → spawn background task → 202); `GET /api/outreach/campaigns` (paginated list with company join); `GET /api/outreach/campaigns/{id}` (full detail with messages + sequence)
- [x] T032 [US1] Register `outreach_router` in `api/main.py` — added import + `app.include_router(outreach_router)` alongside existing routers
- [ ] T033 [US1] Validate US1 end-to-end: run `pytest tests/sdr/scenarios/ -k test_outreach_generation -v` ⚠️ MANUAL STEP — requires DB + ANTHROPIC_API_KEY; confirm cold_email, linkedin_connection, linkedin_followup, call_notes messages present; outreach_confidence_score non-null; status = pending_approval

**Checkpoint**: US1 fully functional — a complete BDR produces all P1 message types and confidence score.

---

## Phase 4: User Story 2 — Human Approval Before Sending (Priority: P2)

**Goal**: Dashboard displays all generated messages; reviewer can Approve / Edit / Reject / Regenerate each; campaign transitions to `ready_to_send` only when all messages are in `approved` or `edited` state; nothing is sent without approval.

**Independent Test**: Open `GET /api/outreach/campaigns/{id}` for a `pending_approval` campaign; call each of the four approval endpoints on separate messages; verify `approval_decisions` rows are created; verify campaign `status = ready_to_send` once all messages resolved; verify `status` never becomes `ready_to_send` with any `pending` messages remaining.

- [x] T034 [P] [US2] Implement approval endpoint handlers in `api/routers/approvals.py` — four POST endpoints: `/campaigns/{id}/messages/{msg_id}/approve`, `/campaigns/{id}/messages/{msg_id}/edit` (accepts `edited_content` per `approval-decision-request.json`), `/campaigns/{id}/messages/{msg_id}/reject`, `/campaigns/{id}/messages/{msg_id}/regenerate`; validate `edited_content` schema when `decision = edited`
- [x] T035 [US2] Implement approval business logic in `api/routers/approvals.py` — (1) guard: return 409 if campaign `status ≠ pending_approval`; (2) create `ApprovalDecision` row; (3) update `OutreachMessage.approval_status`; (4) on `edited`: replace `content` with `edited_content`; (5) on `regenerate`: increment `generation_attempts`; if `generation_attempts ≥ SDR_MAX_REGENERATION_ATTEMPTS` set campaign `status = escalated`; otherwise spawn new stage task for that `message_type` only; (6) after any approve/edit: check if all messages are `approved` or `edited` → if yes, set campaign `status = ready_to_send`
- [x] T036 [US2] Register `approvals` router in `api/main.py` — `app.include_router(approvals_router, prefix="/api")`
- [x] T037 [P] [US2] Create `dashboard/src/components/outreach/MessagePreview.tsx` — renders a single `OutreachMessage`; displays `message_type` label, `rendered_body`, `approval_status` badge (color-coded: pending=yellow, approved=green, edited=blue, rejected=red); accepts `onApprove`, `onEdit`, `onReject`, `onRegenerate` callback props
- [x] T038 [P] [US2] Create `dashboard/src/components/outreach/ApprovalActions.tsx` — button group: Approve / Edit / Reject / Regenerate; Edit opens inline textarea pre-filled with `rendered_body`; submit calls appropriate API endpoint; shows loading spinner during API call; disables buttons while loading; invokes parent callback on success
- [x] T039 [US2] Create `dashboard/src/app/(dashboard)/outreach/[id]/page.tsx` — campaign detail page; fetches `GET /api/outreach/campaigns/{id}` via TanStack Query; renders campaign header (company name, status badge, confidence score); renders `MessagePreview` + `ApprovalActions` for each message in `messages` array; shows campaign-level status in sticky header
- [x] T040 [US2] Wire real-time status updates in `/outreach/[id]/page.tsx` — subscribe to `WS /ws/assignments/{id}/progress` using existing `websocket.ts` client; on `CampaignProgressEvent` received, invalidate the TanStack Query cache for this campaign to trigger refetch; ensures approval state changes and generation progress are reflected without page reload
- [ ] T041 [US2] Validate US2 end-to-end: POST approve on message 1; POST edit (with `edited_content`) on message 2; POST reject on message 3; POST regenerate on message 4; verify `approval_decisions` rows for each; verify `OutreachMessage.approval_status` updated correctly; after approving/editing all non-rejected messages verify campaign `status = ready_to_send`; verify no message reaches an external channel at any point

**Checkpoint**: US2 fully functional — all four approval actions work; campaign gate to `ready_to_send` enforced.

---

## Phase 5: User Story 3 — Multi-Step Follow-up Sequence (Priority: P3)

**Goal**: `email_followup_1`, `email_followup_2`, `email_breakup` messages generated each with a distinct `new_value_point`; `OutreachSequence` with default schedule (days 0/3/7/14) persisted; sequence view visible in dashboard.

**Independent Test**: Inspect all three follow-up messages — each must have a non-empty `new_value_point` field unique from the others; no `rendered_body` may contain "just checking in" or equivalent phrases; `OutreachSequence.schedule` must have 4 steps at days 0, 3, 7, 14.

- [x] T042 [P] [US3] Write `sdr/prompts/email-sequence.md` — system prompt for multi-step follow-up sequence; inputs: `{{company_name}}`, `{{bottleneck}}`, `{{ai_opportunity}}`, `{{cold_email_summary}}`; requires model to declare a `new_value_point` for each follow-up before writing the body; output schema: `{followup_1: {subject, new_value_point, message_body}, followup_2: {subject, new_value_point, message_body}, breakup: {subject, new_value_point, message_body}}`; explicitly prohibit repeating the cold email value proposition verbatim; prohibit "just checking in" and equivalent filler phrases
- [x] T043 [US3] Implement `sdr/stages/stage_06_sequence.py` — invoke Claude API with `email-sequence.md` prompt, passing `PersonalizationContext` fields + cold email `content.observation` as `cold_email_summary`; validate each of the three follow-up messages with `structural.py` (check `new_value_point` non-empty) and `content.py` (prohibited phrases); on validation failure retry up to `SDR_MAX_REGENERATION_ATTEMPTS`; persist `OutreachMessage` rows for `email_followup_1`, `email_followup_2`, `email_breakup` with `sequence_position` 1/2/3; persist `OutreachSequence` with schedule `[{step:0, message_type:'cold_email', recommended_send_day:0}, {step:1, ..., day:3}, {step:2, ..., day:7}, {step:3, ..., day:14}]`
- [x] T044 [US3] Extend `api/runtime/sdr_orchestrator.py` — insert `stage_06_sequence` between `stage_05` and `stage_07` in the pipeline; full pipeline: stage_01 → stage_02 → stage_03 → stage_04 → stage_05 → **stage_06** → stage_07 → stage_08 → stage_09; emit `CampaignProgressEvent` after stage_06 completes
- [x] T045 [P] [US3] Create `dashboard/src/components/outreach/SequenceTimeline.tsx` — visual timeline component; renders each step in `OutreachSequence.schedule` as a numbered node with `message_type` label and `+N days` offset badge; marks completed steps with checkmark; accepts `currentStep` prop for active step highlighting
- [x] T046 [US3] Create `dashboard/src/app/(dashboard)/outreach/[id]/sequence/page.tsx` — sequence detail page; fetches `GET /api/outreach/campaigns/{id}/sequence`; renders `SequenceTimeline` at top; renders each follow-up message card with `new_value_point` highlighted in a distinct callout box; links back to campaign detail `/outreach/[id]`
- [x] T047 [US3] Add sequence endpoint to `api/routers/outreach.py` — `GET /api/outreach/campaigns/{id}/sequence`: fetch `OutreachSequence` + all sequence-type `OutreachMessages` ordered by `sequence_position`; return combined response with schedule and messages
- [ ] T048 [US3] Validate US3 end-to-end: generate a campaign; confirm `messages` array includes `email_followup_1`, `email_followup_2`, `email_breakup`; assert each `content.new_value_point` is non-empty and unique across the three; assert no `rendered_body` matches prohibited phrase regex; confirm `GET /api/outreach/campaigns/{id}/sequence` returns `OutreachSequence` with 4-step schedule

**Checkpoint**: US3 fully functional — follow-up sequence generated with verified distinct value points; sequence view available.

---

## Phase 6: User Story 4 — Campaign Tracking and CRM Update (Priority: P4)

**Goal**: CRM activity record generated for every campaign; campaign list visible in dashboard with status/confidence; all lifecycle transitions captured; response status and meeting booking updatable post-send.

**Independent Test**: Complete a full cycle (generate → approve all messages); verify `CRMActivityRecord` exists with all required fields; open `/outreach` dashboard page and confirm campaign appears with correct `status`, `outreach_confidence_score`, `company_name`; call `PATCH /api/outreach/campaigns/{id}/crm` with `{response_status: "replied_positive", meeting_booked: true}` and confirm the record updates.

- [x] T049 [P] [US4] Write `sdr/prompts/crm-record.md` — system prompt to generate `outreach_summary` narrative; inputs: `{{company_name}}`, `{{channels_used}}`, `{{message_types}}`, `{{bottleneck}}`, `{{ai_opportunity}}`, `{{decision_maker_name}}`, `{{decision_maker_role}}`; output: `{outreach_summary}` as plain text narrative suitable for CRM notes field; max 250 words; no fabricated facts
- [x] T050 [US4] Implement `sdr/stages/stage_08_crm.py` — invoke Claude API with `crm-record.md` prompt; build `CRMActivityRecord` from campaign metadata + `PersonalizationContext` + generated `outreach_summary`; populate all fields per `data-model.md §5`; persist to `crm_activity_records`; confirm `outreach_summary` length ≤ 500 chars
- [x] T051 [US4] Confirm `stage_08_crm` is correctly positioned between `stage_07` and `stage_09` in `sdr_orchestrator.py` pipeline (should already be set in T044 extension; verify and add if missing)
- [x] T052 [P] [US4] Add list + CRM + update endpoints to `api/routers/outreach.py` — `GET /api/outreach/campaigns`: paginated list (page, per_page params; default 20); returns array of `{id, company_name, decision_maker_name, status, outreach_confidence_score, created_at}`; `GET /api/outreach/campaigns/{id}/crm`: return full `CRMActivityRecord` conforming to `crm-activity-record-output.json`; `PATCH /api/outreach/campaigns/{id}/crm`: accept `{response_status?, meeting_booked?}`; update `crm_activity_records` row; return updated record
- [x] T053 [P] [US4] Create `dashboard/src/components/outreach/CampaignCard.tsx` — campaign summary card; displays company name, status badge (color-coded per status enum), confidence score gauge (0–100), decision maker name, `created_at` formatted date; links to `/outreach/[id]` on click
- [x] T054 [US4] Create `dashboard/src/app/(dashboard)/outreach/page.tsx` — campaign list page; fetches `GET /api/outreach/campaigns` via TanStack Query with auto-refresh every 30 seconds; renders `CampaignCard` grid; includes **New Campaign** button that opens modal with BDR selector + tone/meeting-URL form fields; on submit calls `POST /api/outreach/campaigns` and navigates to `/outreach/{new_id}`; add **Outreach** link to existing `Sidebar.tsx` navigation
- [ ] T055 [US4] Validate US4 end-to-end: complete a full generate + approve cycle; call `GET /api/outreach/campaigns/{id}/crm`; assert all required CRM fields populated; open `/outreach` dashboard; assert campaign card shows correct status and confidence score; call `PATCH /api/outreach/campaigns/{id}/crm` with `meeting_booked: true`; assert field updated in DB and returned in subsequent GET

**Checkpoint**: US4 fully functional — CRM records generated; campaign list operational; post-send updates work.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Hardening, observability, scenario tests, and documentation validation across all user stories.

- [x] T056 [P] Implement duplicate campaign detection guard in `api/routers/outreach.py POST /api/outreach/campaigns` — before creating campaign, call `episodic.py` 90-day duplicate check; return HTTP 409 with body `{error: "duplicate_campaign", prior_campaign_id: "..."}` if match found; log duplicate detection event
- [x] T057 [P] Add max-regeneration escalation guard in `api/routers/approvals.py` — when `decision = regenerated` and `OutreachMessage.generation_attempts ≥ SDR_MAX_REGENERATION_ATTEMPTS`, set campaign `status = escalated` with `escalation_reason = "max_regeneration_attempts_reached for message_type {type}"`; do not spawn new generation task
- [x] T058 [P] Add WebSocket escalation event in `sdr_orchestrator.py` — when `EscalationRequired` caught at any stage, emit `CampaignProgressEvent(status="escalated", escalation_reason=e.reason, stage=current_stage)` before halting; verify dashboard `/outreach/[id]` page displays escalation reason as alert banner
- [x] T059 [P] Implement `sdr/tools/load_offer_library.py` — CLI script reading `config/offer-library.json`; for each offer entry, upsert into `sdr_knowledge` table (columns: `id`, `category='offer'`, `name`, `description`, `keywords TEXT[]`, `updated_at`); print count of upserted records; referenced in `quickstart.md Step 3`
- [x] T060 [P] Write `tests/sdr/scenarios/test_outreach_generation.py` — end-to-end scenario: load fixture BDR (all fields populated, confidence 0.8); run full orchestrator pipeline; assert all 9 message types in `pending_approval` state; assert `outreach_confidence_score ≥ 65`; assert all required `content` fields present per `data-model.md §2`; assert no `rendered_body` contains fabricated facts not in fixture BDR
- [x] T061 [P] Write `tests/sdr/scenarios/test_low_confidence_escalation.py` — scenario: load fixture BDR with confidence 0.3; run orchestrator; assert campaign `status = escalated` after stage_03; assert no `OutreachMessage` rows created; assert `escalation_reason` field populated
- [x] T062 [P] Write `tests/sdr/contract/test_contracts.py` — validate all four JSON contracts using `jsonschema`; for each contract: load schema from `contracts/`; load fixture data; assert fixture validates against schema; assert required fields pass; assert missing required fields produce validation error
- [ ] T063 Run `quickstart.md` Step 4 full test suite: `pytest tests/sdr/unit/ -v && pytest tests/sdr/scenarios/ -v && pytest tests/sdr/contract/ -v`; confirm all pass before marking phase complete

**Checkpoint**: All scenarios pass; guards in place; offer library tooling ready; quickstart validated.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — start immediately
- **Foundational (Phase 2)**: Requires Phase 1 complete — **BLOCKS all user story phases**
- **US1 (Phase 3)**: Requires Phase 2 complete — no dependency on US2/US3/US4
- **US2 (Phase 4)**: Requires Phase 2 complete + US1 complete (approval acts on US1-generated messages)
- **US3 (Phase 5)**: Requires Phase 2 complete + US1 complete (sequence follows cold email)
- **US4 (Phase 6)**: Requires Phase 2 complete + US1 complete + US3 complete (CRM record includes all message types)
- **Polish (Phase 7)**: Requires all user story phases complete

### User Story Dependencies

```
Phase 1 (Setup)
    └─► Phase 2 (Foundational)
            ├─► Phase 3 (US1 — Outreach Generation) ←── MVP
            │       ├─► Phase 4 (US2 — Approval)
            │       ├─► Phase 5 (US3 — Sequence)
            │       │       └─► Phase 6 (US4 — Tracking)
            │       └─────────► Phase 6 (US4 — Tracking)
            └───────────────────────────────────────► Phase 7 (Polish)
```

### Within Each Phase

- All `[P]`-marked tasks can run in parallel
- Within US1: T019–T029 all parallelisable; T030 depends on T019–T029 conceptually complete; T031 depends on T030; T032 depends on T031
- Within US2: T034–T035 sequential (T035 extends T034); T037–T038 parallelisable; T039 depends on T037 + T038; T040 extends T039
- Within US3: T042 (prompt) parallelisable; T043 depends on T042; T044 extends T043; T045 parallelisable; T046 depends on T045 + T047
- Within US4: T049 (prompt) parallelisable; T050 depends on T049; T052–T053 parallelisable; T054 depends on T052 + T053

### Parallel Opportunities

```bash
# Phase 2 — run all at once after migrations applied:
T010 sdr/models/personalization.py
T011 sdr/models/campaign.py
T012 sdr/models/message.py
T013 sdr/memory/working.py
T014 sdr/memory/episodic.py
T015 sdr/memory/semantic.py
T016 sdr/scoring/outreach_confidence.py
T017 sdr/validation/structural.py
T018 sdr/validation/content.py

# Phase 3 — prompts + early stages in parallel:
T019 sdr/stages/stage_01_validate.py
T020 sdr/stages/stage_02_extract.py
T021 sdr/stages/stage_03_gate.py
T022 sdr/prompts/email-cold.md
T023 sdr/prompts/linkedin-connection.md
T024 sdr/prompts/linkedin-followup.md
T025 sdr/prompts/call-notes.md
T026 sdr/stages/stage_04_email.py     # after T022
T027 sdr/stages/stage_05_linkedin.py  # after T023+T024
T028 sdr/stages/stage_07_call_notes.py # after T025
T029 sdr/stages/stage_09_score.py
```

---

## Implementation Strategy

### MVP First (User Story 1 — Phase 3 only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational (migrations + models + utilities)
3. Complete Phase 3: US1 outreach generation (stages 01–05 + 07 + 09, API router, basic campaign endpoint)
4. **Stop and validate**: run end-to-end scenario, inspect generated messages
5. Demo to Sales Team: one BDR in → cold email + LinkedIn + call notes out

### Incremental Delivery

1. Setup + Foundational → foundation ready
2. US1 → MVP: BDR-to-outreach pipeline working
3. US2 → Approval UI live: Sales team can review and approve in dashboard
4. US3 → Full sequence: multi-step follow-up campaigns available
5. US4 → Tracking live: CRM records + campaign management operational
6. Polish → Production-hardened: guards, tests, monitoring

### Parallel Team Strategy (if 2+ developers)

After Phase 2 completes:
- **Developer A**: US1 (stages + orchestrator + API)
- **Developer B**: US2 dashboard (MessagePreview + ApprovalActions components) — unblocked once US1 API routes are stubbed

After US1 complete:
- **Developer A**: US3 (sequence stage + dashboard)
- **Developer B**: US4 (CRM stage + campaign list page)

---

## Notes

- `[P]` tasks write to different files with no shared state — safe to run concurrently
- All prompts in `sdr/prompts/` must include the constitution §XII tone constraint section
- No message may transition to `ready_to_send` without an `ApprovalDecision` row — enforced at DB and API layers
- Commit after each Checkpoint to keep history clean and rollback points clear
- Stop at any Checkpoint to demo or validate the user story independently
- Do not skip structural + content validation — it is the primary defense against fabricated outreach
