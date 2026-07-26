# Implementation Plan: SDR-002 Sales Development Representative

**Branch**: `002-sdr-002-outreach` | **Date**: 2026-07-21 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `specs/001-bds-001-discovery/001-sdr/spec.md`

## Summary

SDR-002 is a Digital Employee that converts Business Discovery Reports produced by BDS-001
into personalized, human-approved sales outreach packages. The employee implements a 9-stage
pipeline using Claude AI as the generation engine, producing cold emails, LinkedIn messages,
multi-step follow-up sequences, call preparation notes, and CRM activity records. A
confidence-gated pre-generation decision gate enforces quality before any message is
produced. Human approval is a non-bypassable stage before any outreach enters ready-to-send
status. SDR-002 is integrated into TechNova OS as a second Digital Employee alongside
BDS-001, sharing the existing FastAPI backend, PostgreSQL database, and Next.js dashboard.

## Technical Context

### SDR-002 Runtime (new — mirrors BDS-001 src/ pattern)

| Attribute | Value |
|---|---|
| Language | Python 3.12 |
| Generation Engine | Claude API (claude-sonnet-4-6) |
| Input Format | Business Discovery Report — Markdown + JSON (BDS-001 output) |
| Storage | PostgreSQL 15 (campaigns, messages, approvals); Working Memory (in-process dict) |
| Testing | pytest 8.x + scenario-based output validation |
| Performance | Outreach package generation ≤ 5 minutes per campaign (SC-005) |
| Accuracy | 0% fabricated facts; 100% required personalization elements present |

### FastAPI Backend (existing — extended)

| Attribute | Value |
|---|---|
| New routes | `api/routers/outreach.py`, `api/routers/approvals.py` |
| New migrations | `009_outreach_campaigns.sql`, `010_outreach_messages.sql`, `011_crm_records.sql` |
| WebSocket | Reuses existing WS infrastructure for campaign status events |
| Auth | Reuses existing JWT auth (no changes) |

### Next.js Dashboard (existing — extended)

| Attribute | Value |
|---|---|
| New pages | `/outreach` (campaign list), `/outreach/[id]` (approval interface) |
| UI pattern | Follows existing shadcn/ui + TanStack Query patterns |
| Approval interface | Message preview panel + 4 action buttons (Approve / Edit / Reject / Regenerate) |

**Target Platform**: Same as BDS-001 — Linux server, Docker Compose
**Scale/Scope**: Multiple outreach campaigns per day; one campaign per Business Discovery Report

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Check | Status |
|---|---|---|
| I. Business First | Every SDR-002 stage (validate, extract, gate, generate, approve, track) traces to a documented FR. No stage exists without a business justification in the spec. | ✅ PASS |
| II. Evidence Driven | Outreach confidence score accompanies every campaign output. All message generation is blocked until BDR confidence is validated. Evidence sourcing is enforced at Stage 2 (extraction); no claim is allowed without a BDR field reference. | ✅ PASS |
| III. Accuracy Over Speed | Generation quality is enforced by structural validation post-generation; the 5-minute SLA is secondary to 0% fabrication and 100% personalization completeness. | ✅ PASS |
| IV. Critical Thinking | Stage 3 (Pre-Generation Gate) applies five sequential verification conditions before proceeding. Any unmet condition triggers escalation rather than continuation. | ✅ PASS |
| V. Outcome Focused | All pipeline stages produce outputs that map to a success criterion (SC-001 through SC-009). No stage produces information without a downstream use in the outreach package or CRM record. | ✅ PASS |
| VI. Continuous Improvement | Episodic memory captures outreach outcomes, reply rates, and meeting bookings per campaign. Long-term memory stores successful messaging patterns by industry for use in future generation. | ✅ PASS |
| VII. Personalization is Mandatory | The email generation prompt (Stage 4) and LinkedIn prompt (Stage 5) require all mandatory personalization elements as structured inputs; output is validated for their presence. | ✅ PASS |
| VIII. Human-Gated Sending | The Approval Gate is a hard dependency between Stage 8 output and ready-to-send status. The API enforces this: no `status = ready_to_send` without an `approval_decisions` row with `decision = approved` or `edited`. | ✅ PASS |
| IX. Evidence-Only Outreach | Stage 2 produces a `PersonalizationContext` struct containing only fields sourced from the BDR. The generation prompts are forbidden from introducing facts not present in this struct. | ✅ PASS |
| X. Value-Driven Follow-up | The sequence generator (Stage 6) receives the prior messages as context; its prompt explicitly requires a distinct value point and rejects any output containing generic checking-in phrases. | ✅ PASS |
| XI. Confidence-Gated Escalation | Stage 3 checks all six escalation trigger conditions. The gate is implemented as an early-return with escalation record creation; it never silently continues. | ✅ PASS |
| XII. Consultative, Not Promotional | All generation prompts include a tone constraint section derived from `constitution.md §XII`. A post-generation content validator checks for prohibited promotional patterns. | ✅ PASS |

**Gate result: PASS — No violations. Complexity Tracking section omitted.**

## Project Structure

### Documentation (this feature)

```text
specs/001-bds-001-discovery/001-sdr/
├── plan.md              ← This file
├── research.md          ← Phase 0 output (resolved decisions)
├── data-model.md        ← Phase 1 output (entity definitions)
├── quickstart.md        ← Phase 1 output (setup guide)
├── checklists/
│   └── requirements.md  ← Spec quality checklist (all passed)
├── contracts/
│   ├── outreach-campaign-input.json       ← BDR + campaign settings → trigger
│   ├── outreach-campaign-output.json      ← Full campaign package
│   ├── approval-decision-request.json     ← Human approval action
│   └── crm-activity-record-output.json    ← Structured CRM record
└── tasks.md             ← Phase 2 output (/sp.tasks — NOT created here)
```

### Source Code (repository root — additions only)

```text
sdr/                                 # SDR-002 Digital Employee Runtime (NEW)
├── stages/
│   ├── stage_01_validate.py         # Read BDR; validate structure + confidence threshold
│   ├── stage_02_extract.py          # Extract PersonalizationContext from BDR
│   ├── stage_03_gate.py             # Pre-generation decision gate (5 conditions + 6 escalations)
│   ├── stage_04_email.py            # Generate personalized cold email
│   ├── stage_05_linkedin.py         # Generate LinkedIn connection + follow-up messages
│   ├── stage_06_sequence.py         # Generate multi-step email sequence + follow-up schedule
│   ├── stage_07_call_notes.py       # Generate call preparation notes for AE
│   ├── stage_08_crm.py              # Generate CRM activity record + outreach summary
│   └── stage_09_score.py            # Compute outreach confidence score
├── prompts/
│   ├── email-cold.md                # Cold email generation system prompt
│   ├── linkedin-connection.md       # LinkedIn connection message prompt
│   ├── linkedin-followup.md         # LinkedIn follow-up message prompt
│   ├── email-sequence.md            # Multi-step sequence generation prompt
│   ├── call-notes.md                # Call preparation notes prompt
│   └── crm-record.md                # CRM record generation prompt
├── models/
│   ├── campaign.py                  # OutreachCampaign, CampaignStatus enum
│   ├── message.py                   # OutreachMessage, MessageType, ApprovalStatus enums
│   └── personalization.py           # PersonalizationContext (strict BDR-sourced struct)
├── scoring/
│   └── outreach_confidence.py       # 4-factor outreach confidence scorer (0–100)
├── validation/
│   ├── structural.py                # Required-field presence checks per message type
│   └── content.py                   # Prohibited phrase detector + tone validator
└── memory/
    ├── working.py                   # Per-campaign in-process context dict
    ├── episodic.py                  # Past outreach outcomes (PostgreSQL)
    └── semantic.py                  # Messaging patterns + industry knowledge (PostgreSQL)

api/routers/                         # FastAPI route additions (NEW)
├── outreach.py                      # POST /api/outreach/campaigns
│                                    # GET  /api/outreach/campaigns
│                                    # GET  /api/outreach/campaigns/{id}
│                                    # POST /api/outreach/campaigns/{id}/regenerate
└── approvals.py                     # POST /api/outreach/campaigns/{id}/messages/{msg_id}/approve
                                     # POST /api/outreach/campaigns/{id}/messages/{msg_id}/edit
                                     # POST /api/outreach/campaigns/{id}/messages/{msg_id}/reject
                                     # POST /api/outreach/campaigns/{id}/messages/{msg_id}/regenerate

api/runtime/
└── sdr_orchestrator.py              # Background asyncio task: sequences SDR stages 1–9

migrations/
├── 009_outreach_campaigns.sql       # outreach_campaigns table
├── 010_outreach_messages.sql        # outreach_messages + approval_decisions tables
└── 011_crm_records.sql              # crm_activity_records table

dashboard/src/app/(dashboard)/       # Next.js dashboard additions (NEW)
└── outreach/
    ├── page.tsx                     # Campaign list: status, company, date, confidence score
    └── [id]/
        ├── page.tsx                 # Campaign detail: message previews + approval actions
        └── sequence/page.tsx        # Follow-up sequence editor + schedule view

dashboard/src/components/outreach/   # New dashboard components (NEW)
├── CampaignCard.tsx                 # Campaign summary card
├── MessagePreview.tsx               # Rendered message with approval action bar
├── ApprovalActions.tsx              # Approve / Edit / Reject / Regenerate button group
└── SequenceTimeline.tsx             # Visual follow-up schedule timeline

tests/sdr/                           # SDR-002 test suites (NEW)
├── unit/                            # Stage-level unit tests
├── scenarios/                       # End-to-end outreach generation scenarios
└── contract/                        # Contract schema validation tests
```

**Structure Decision**: SDR-002 follows the same module isolation pattern as BDS-001.
The runtime (`sdr/`) is never imported by the Next.js layer. The FastAPI backend is the
only consumer of the SDR runtime. Adding a future Digital Employee requires a new module
directory and no changes to `sdr/` or `src/`.

## Architecture Overview

### Component Roles

| Layer | Component | Technology | Role |
|---|---|---|---|
| Input | BDR Reader | Python (pydantic) | Parses BDS-001 Markdown + JSON report |
| Runtime | Validation | Python (stage_01) | Validates BDR structure and confidence threshold |
| Runtime | Context Extractor | Python (stage_02) | Produces PersonalizationContext struct |
| Runtime | Decision Gate | Python (stage_03) | Enforces 5 pre-generation conditions; triggers escalation |
| Runtime | Generation Engine | Claude API | Generates all message types from PersonalizationContext |
| Runtime | Content Validator | Python (validation/) | Checks required fields + prohibited phrases post-generation |
| Runtime | Confidence Scorer | Python (stage_09) | Computes 4-factor outreach confidence score |
| API | REST endpoints | FastAPI | Campaign CRUD, approval actions, campaign status |
| API | WebSocket | FastAPI WS | Real-time campaign status events to dashboard |
| Persistence | Campaign Store | PostgreSQL 15 | Campaign, message, approval, CRM record persistence |
| Persistence | Working Memory | Python dict | Per-campaign in-process context (cleared after Stage 9) |
| Persistence | Episodic Memory | PostgreSQL 15 | Past campaign outcomes, reply rates, meeting bookings |
| Persistence | Semantic Memory | PostgreSQL 15 | Successful messaging patterns by industry |
| Presentation | Approval UI | Next.js 15 | Message preview, approval actions, campaign tracking |

### System Request Flow

```
[Operator: TechNova OS Dashboard]
      │  POST /api/outreach/campaigns  { bdr_id, campaign_settings }
      ▼
[FastAPI Backend]
      │  Validates JWT → Creates OutreachCampaign (status=draft) → Spawns asyncio background task
      ▼
[SDR Orchestrator  (asyncio background task)]
      │
      │  Stage 1:  stage_01_validate.py    → BDR validated; confidence check passes
      │  Stage 2:  stage_02_extract.py     → PersonalizationContext produced
      │  Stage 3:  stage_03_gate.py        → All 5 gate conditions met (or → Escalation)
      │  Stage 4:  stage_04_email.py       → Cold email generated + validated
      │  Stage 5:  stage_05_linkedin.py    → LinkedIn connection + follow-up generated
      │  Stage 6:  stage_06_sequence.py    → Email sequence + follow-up schedule generated
      │  Stage 7:  stage_07_call_notes.py  → Call preparation notes generated
      │  Stage 8:  stage_08_crm.py         → CRM activity record + outreach summary generated
      │  Stage 9:  stage_09_score.py       → Outreach confidence score computed
      │            → Campaign status → pending_approval
      │            → All OutreachMessages persisted
      │
      │  After each stage → emits CampaignProgressEvent via WebSocket
      ▼
[FastAPI WebSocket]
      │  Pushes status event to dashboard
      ▼
[Dashboard — /outreach/[id] page]
      │  Displays all generated messages for review
      │  Reviewer selects: Approve / Edit / Reject / Regenerate
      │
      │  POST /api/outreach/campaigns/{id}/messages/{msg_id}/approve
      ▼
[FastAPI → approvals.py]
      │  Creates ApprovalDecision row; updates OutreachMessage status → approved
      │  When ALL messages approved → Campaign status → ready_to_send
      ▼
[Dashboard — status updated]
      │  CRM activity record surfaced for downstream handoff

[Escalation path — Stage 3]
      └→ EscalationRecord created; Campaign status → escalated
         → WebSocket pushes escalation event
         → Dashboard alert banner with reason
         → Orchestrator halts; awaits PATCH /api/escalations/{id}/resolve
```

### Memory Architecture

```
┌─────────────────────────────────────────────────────────────┐
│ Working Memory (per campaign — in-process dict)             │
│  current_company, personalization_context,                  │
│  generated_messages[], current_stage                        │
│  Cleared after Stage 9 completes                            │
├─────────────────────────────────────────────────────────────┤
│ Episodic Memory (PostgreSQL — outreach_episodes table)      │
│  past_campaigns[], reply_rates, meeting_outcomes            │
│  Used for: duplicate detection, prior-outreach check        │
├─────────────────────────────────────────────────────────────┤
│ Long-Term Memory (PostgreSQL — sdr_patterns table)          │
│  successful_messaging_patterns, industry_insights           │
│  conversion_patterns                                        │
│  Updated via: meeting outcome feedback, reply analysis      │
├─────────────────────────────────────────────────────────────┤
│ Semantic Memory (PostgreSQL — sdr_knowledge table)          │
│  sales_methodology, technova_services                       │
│  industry_knowledge, communication_principles               │
└─────────────────────────────────────────────────────────────┘
```

### Outreach Confidence Scoring Design

Every campaign carries an `outreach_confidence_score` (0–100) computed from four factors:

- **BDR Quality** (30 pts): Completeness of the input BDR (all required fields populated, BDR confidence score)
- **Personalization Depth** (30 pts): Number of personalization elements extracted (company, bottleneck, AI opportunity, decision maker role, ROI estimate, workflow detail)
- **Offer Match** (25 pts): Strength of the match between identified AI opportunity and TechNova Offer Library entries
- **Decision Maker Clarity** (15 pts): Confidence in decision maker identity (name + role + channel confirmed)

Threshold for generation gate: configurable per campaign; **default 65** (slightly above BDS-001's 60 since outreach quality affects brand reputation directly).

### Generation Engine Design

Each message type is generated by a separate, specialized Claude prompt:

| Stage | Prompt | Required Inputs from PersonalizationContext |
|---|---|---|
| Stage 4 | email-cold.md | company_name, industry, bottleneck, ai_opportunity, roi_estimate, decision_maker_role, meeting_booking_url |
| Stage 5a | linkedin-connection.md | company_name, industry, bottleneck, decision_maker_name |
| Stage 5b | linkedin-followup.md | company_name, ai_opportunity, prior_message_summary |
| Stage 6 | email-sequence.md | all Stage 4 inputs + cold_email_summary |
| Stage 7 | call-notes.md | full PersonalizationContext |
| Stage 8 | crm-record.md | campaign_id, company, channel, message_types_generated |

All prompts include:
- The constitution §XII tone constraint (consultative, not promotional)
- An explicit prohibition against inventing facts not present in the PersonalizationContext input
- A required output schema (structured JSON) that is validated post-generation

## Phase 0: Research Summary

See `research.md` for full decision rationale. Key resolved decisions:

| Unknown | Decision |
|---|---|
| AI generation engine | Claude API, claude-sonnet-4-6 — matches BDS-001; no new vendor |
| Prompt strategy | One Claude call per message type (9 total); structured JSON output; separate prompts maximize quality over bundled generation |
| Minimum confidence threshold default | 65 (configurable per campaign); rationale in research.md |
| Outreach confidence scoring | 4-factor weighted score (0–100): BDR Quality, Personalization Depth, Offer Match, Decision Maker Clarity |
| Content validation | Two-layer: structural (required fields present) + content (prohibited phrase regex) |
| Human approval interface | New pages in existing TechNova OS dashboard; no new UI framework |
| CRM record format | JSON output only (Version 1); delivery to CRM Employee is a future phase |
| Duplicate outreach detection | Check `outreach_campaigns` table for same `bdr_report_id` + `decision_maker_id` within 90-day window |
| Follow-up distinctiveness enforcement | Sequence generator receives prior messages as context; prompt requires explicit "new value point" field before message body |

## Phase 1: Design Outputs

- `research.md` — resolved all technical unknowns
- `data-model.md` — entity schemas for all 8 key entities
- `contracts/` — 4 JSON Schema contracts covering I/O boundaries
- `quickstart.md` — SDR-002 setup guide (extends BDS-001 quickstart)
