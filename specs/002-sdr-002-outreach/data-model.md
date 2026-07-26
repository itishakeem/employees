# Data Model: SDR-002 Sales Development Representative

**Branch**: `002-sdr-002-outreach` | **Date**: 2026-07-21
**Source**: spec.md Key Entities + plan.md Architecture Overview

---

## Entity Overview

```
BusinessDiscoveryReport (BDS-001 output — read-only input to SDR-002)
        │
        │ 1:1
        ▼
OutreachCampaign ──────────────────────────────────────────────┐
        │                                                       │
        │ 1:many                                               │
        ▼                                                      │
OutreachMessage                                                │
        │                                                      │
        │ 0:1 (one per message)                               │
        ▼                                                      │
ApprovalDecision                                              │
                                                              │
OutreachCampaign → 1:1 → CRMActivityRecord ◄──────────────────┘
OutreachCampaign → 1:1 → OutreachSequence
OutreachSequence → 1:many → OutreachMessage (follow-up type)
PersonalizationContext (in-memory struct, not persisted)
OutreachConfidenceScore (embedded in OutreachCampaign)
```

---

## 1. OutreachCampaign

Represents a complete SDR-002 assignment triggered by one Business Discovery Report.

**Table**: `outreach_campaigns`

| Field | Type | Constraints | Description |
|---|---|---|---|
| id | UUID | PK, NOT NULL | Unique campaign identifier |
| bdr_report_id | UUID | NOT NULL, FK → bdr_reports(id) | Source Business Discovery Report |
| company_id | UUID | NOT NULL, FK → companies(id) | Target prospect company |
| decision_maker_id | UUID | FK → decision_makers(id) | Primary contact targeted (nullable if escalated) |
| campaign_settings | JSONB | NOT NULL | Tone config, ICP definition, offer library ref, meeting URL |
| status | TEXT | NOT NULL | One of: draft, generating, pending_approval, ready_to_send, escalated, rejected |
| outreach_confidence_score | INTEGER | 0–100 | Computed by Stage 9; null until Stage 9 completes |
| escalation_reason | TEXT | | Populated when status = escalated |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT now() | Campaign creation timestamp |
| updated_at | TIMESTAMPTZ | NOT NULL | Last status change timestamp |
| created_by | UUID | FK → users(id) | Operator who triggered the campaign |

**Status transitions**:
```
draft → generating → pending_approval → ready_to_send
      → escalated  (at any stage if gate or confidence fails)
pending_approval → rejected (reviewer rejects all messages)
```

**Indexes**: `(bdr_report_id, decision_maker_id, created_at DESC)` for duplicate detection.

---

## 2. OutreachMessage

A single generated message within a campaign (one row per message type).

**Table**: `outreach_messages`

| Field | Type | Constraints | Description |
|---|---|---|---|
| id | UUID | PK, NOT NULL | Unique message identifier |
| campaign_id | UUID | NOT NULL, FK → outreach_campaigns(id) ON DELETE CASCADE | Parent campaign |
| message_type | TEXT | NOT NULL | One of: cold_email, linkedin_connection, linkedin_followup, email_followup_1, email_followup_2, email_breakup, call_notes |
| channel | TEXT | NOT NULL | One of: email, linkedin, contact_form |
| sequence_position | INTEGER | | Order within sequence (null for non-sequence types) |
| content | JSONB | NOT NULL | Structured message content (schema varies by message_type) |
| rendered_body | TEXT | NOT NULL | Plain-text rendered version for display |
| approval_status | TEXT | NOT NULL, DEFAULT 'pending' | One of: pending, approved, edited, rejected |
| outreach_confidence_score | INTEGER | 0–100 | Per-message quality score |
| generation_attempts | INTEGER | NOT NULL, DEFAULT 1 | Incremented on regeneration |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT now() | |
| updated_at | TIMESTAMPTZ | NOT NULL | Last approval status change |

**Content JSONB schema by message_type**:

`cold_email`:
```json
{
  "subject": "string",
  "opening": "string",
  "observation": "string",
  "bottleneck": "string",
  "ai_opportunity": "string",
  "expected_outcome": "string",
  "cta": "string",
  "closing": "string"
}
```

`linkedin_connection` / `linkedin_followup`:
```json
{
  "message_body": "string",
  "char_count": "integer"
}
```

`email_followup_1` / `email_followup_2` / `email_breakup`:
```json
{
  "subject": "string",
  "new_value_point": "string",
  "message_body": "string"
}
```

`call_notes`:
```json
{
  "company_summary": "string",
  "key_bottlenecks": ["string"],
  "ai_opportunity": "string",
  "recommended_talking_points": ["string"],
  "objection_preparation": ["string"],
  "roi_context": "string"
}
```

---

## 3. ApprovalDecision

Records the human reviewer's action on a specific message.

**Table**: `approval_decisions`

| Field | Type | Constraints | Description |
|---|---|---|---|
| id | UUID | PK, NOT NULL | |
| message_id | UUID | NOT NULL, FK → outreach_messages(id) ON DELETE CASCADE | |
| decision | TEXT | NOT NULL | One of: approved, edited, rejected, regenerated |
| edited_content | JSONB | | Populated only when decision = edited; full replacement content |
| decided_by | UUID | NOT NULL, FK → users(id) | Reviewer |
| decided_at | TIMESTAMPTZ | NOT NULL, DEFAULT now() | |
| notes | TEXT | | Optional reviewer comment |

**Business rule**: An `outreach_message` can have at most one non-`regenerated` ApprovalDecision.
On Regenerate, the old message row is soft-replaced by a new one (generation_attempts incremented).

---

## 4. OutreachSequence

Stores the follow-up schedule and timing for the email sequence within a campaign.

**Table**: `outreach_sequences`

| Field | Type | Constraints | Description |
|---|---|---|---|
| id | UUID | PK, NOT NULL | |
| campaign_id | UUID | NOT NULL, UNIQUE, FK → outreach_campaigns(id) ON DELETE CASCADE | One sequence per campaign |
| schedule | JSONB | NOT NULL | Ordered list of steps with recommended_send_day offsets |
| current_step | INTEGER | NOT NULL, DEFAULT 0 | Index of the next step to execute |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT now() | |

**Schedule JSONB schema**:
```json
[
  { "step": 0, "message_type": "cold_email",      "recommended_send_day": 0  },
  { "step": 1, "message_type": "email_followup_1", "recommended_send_day": 3  },
  { "step": 2, "message_type": "email_followup_2", "recommended_send_day": 7  },
  { "step": 3, "message_type": "email_breakup",    "recommended_send_day": 14 }
]
```

---

## 5. CRMActivityRecord

Structured output for downstream CRM Employee consumption.

**Table**: `crm_activity_records`

| Field | Type | Constraints | Description |
|---|---|---|---|
| id | UUID | PK, NOT NULL | |
| campaign_id | UUID | NOT NULL, UNIQUE, FK → outreach_campaigns(id) ON DELETE CASCADE | |
| company_name | TEXT | NOT NULL | |
| decision_maker_name | TEXT | | |
| decision_maker_role | TEXT | | |
| channels_used | TEXT[] | NOT NULL | e.g., ['email', 'linkedin'] |
| message_types_generated | TEXT[] | NOT NULL | All message types in the campaign |
| outreach_summary | TEXT | NOT NULL | Generated narrative summary |
| approval_status | TEXT | NOT NULL | Overall campaign approval status |
| send_status | TEXT | NOT NULL, DEFAULT 'pending' | pending / sent / partially_sent |
| response_status | TEXT | | null / replied_positive / replied_negative / no_reply |
| meeting_booked | BOOLEAN | NOT NULL, DEFAULT false | |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT now() | |
| updated_at | TIMESTAMPTZ | NOT NULL | |

---

## 6. PersonalizationContext (In-Memory Struct — not persisted)

Produced by Stage 2 from the BDR input. Passed as input to all generation stages.
Cleared from working memory after Stage 9.

**Python dataclass** (`sdr/models/personalization.py`):

```python
@dataclass
class PersonalizationContext:
    # Company
    company_name: str
    industry: str
    company_size_estimate: str | None
    recent_activity: str | None

    # Decision Maker
    decision_maker_name: str | None
    decision_maker_role: str
    decision_maker_linkedin: str | None
    decision_maker_email: str | None

    # Business Intelligence (all sourced from BDR — no inference)
    workflow_summary: str
    primary_bottleneck: str
    secondary_bottlenecks: list[str]

    # AI Opportunity
    primary_ai_opportunity: str
    matched_technova_offer: str          # From TechNova Offer Library
    roi_estimate: str | None             # Qualified estimate from BDR ("up to X hrs/week")
    expected_business_outcome: str

    # Campaign Config
    tone: str                            # professional | friendly | assertive
    meeting_booking_url: str
    bdr_confidence_score: float          # 0.0–1.0 from BDS-001
```

**Invariant**: Every field in PersonalizationContext MUST be sourced from the BDR or
campaign configuration. Stage 2 MUST NOT infer, assume, or fabricate any field value.
Fields without a BDR source are set to `None`; the gate (Stage 3) determines whether
a `None` value triggers escalation.

---

## 7. OutreachConfidenceScore (Value Object)

Computed by Stage 9. Embedded in `outreach_campaigns.outreach_confidence_score`.

**Breakdown structure** (also stored in `campaign_settings` JSONB for operator transparency):

```json
{
  "total": 72,
  "breakdown": {
    "bdr_quality":            { "score": 22, "max": 30 },
    "personalization_depth":  { "score": 24, "max": 30 },
    "offer_match":            { "score": 18, "max": 25 },
    "decision_maker_clarity": { "score":  8, "max": 15 }
  },
  "threshold": 65,
  "result": "pass"
}
```

---

## 8. ApprovalDecision (Value Object — already captured in Table 3)

**Enum values**: `approved` | `edited` | `rejected` | `regenerated`

State machine per OutreachMessage:
```
pending → approved     (reviewer clicks Approve)
pending → edited       (reviewer clicks Edit + submits changes)
pending → rejected     (reviewer clicks Reject)
pending → regenerated  (reviewer clicks Regenerate → new OutreachMessage created → pending)
```

Only `approved` and `edited` allow the parent campaign to transition to `ready_to_send`.
All messages in a campaign must be in `approved` or `edited` state for campaign transition.

---

## Database Migrations

Three new SQL migration files required:

**009_outreach_campaigns.sql**
- Creates `outreach_campaigns` table
- Creates `outreach_sequences` table
- Index on `(bdr_report_id, decision_maker_id, created_at DESC)`

**010_outreach_messages.sql**
- Creates `outreach_messages` table
- Creates `approval_decisions` table
- Index on `(campaign_id, message_type)` for approval workflow queries

**011_crm_records.sql**
- Creates `crm_activity_records` table
- Index on `(campaign_id)` and `(company_name, created_at DESC)`
