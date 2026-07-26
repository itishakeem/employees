# Data Model: TechNova OS v1 — Modular Monolith Platform

Scope: only entities that are **new** or **materially changed** by this feature. Existing
per-employee entities (research assignments, qualified companies, outreach campaigns/messages/
sequences, CRM activity records, etc.) are unchanged and documented in their own prior specs —
they are not restated here.

## DigitalEmployee (changed)

Existing table `digital_employees` (migration `008_employee_registry.sql`) is extended, not
replaced. Today it has exactly one seeded row (`bds-001`); `sdr-002` is not seeded, which is why
`api/routers/employees.py` currently hardcodes a `de.id = 'sdr-002'` join condition instead of
reading a real row.

| Column | Type | Notes |
|---|---|---|
| `id` | TEXT PK | e.g. `bds-001`, `sdr-002` — unchanged |
| `name` | TEXT | unchanged |
| `mission` | TEXT | unchanged |
| `status` | TEXT | unchanged (`active`/`inactive`) |
| `current_assignment_id` | UUID FK | unchanged |
| `current_stage` | TEXT | unchanged |
| `confidence_last_run` | FLOAT | unchanged |
| `reports_generated` | INTEGER | unchanged |
| `responsibilities` | TEXT[] | unchanged |
| `capabilities` | TEXT[] | **new** — machine-readable capability tags (e.g. `research`, `outreach`, `email-send`), used by the Approval Center and future permissioning |
| `health` | TEXT | **new** — `ok` \| `degraded` \| `error`; set by the employee's own registration/heartbeat, surfaced on its dashboard card |
| `version` | TEXT | **new** — the employee blueprint's own version string, independent of platform version |

Seed: `sdr-002` gets a real seed row (Phase 2), removing the need for the hardcoded join.
Registration (Phase 2) upserts `capabilities`/`health`/`version`/`responsibilities` from each
employee's blueprint at startup — `name`/`mission` stay hand-authored (business content, not
inferred from code).

## Approval (new, unified)

Replaces the SDR-only per-message approval flow and the (currently broken) BDS-001 escalation
table as the single home for every human-gated decision, per Constitution Principle XV.

| Column | Type | Notes |
|---|---|---|
| `id` | UUID PK | |
| `employee_id` | TEXT FK → `digital_employees.id` | who raised it |
| `kind` | TEXT | discriminator: `bds_escalation` \| `sdr_outreach_message` (extensible) |
| `status` | TEXT | `pending` \| `approved` \| `edited` \| `rejected` \| `retry_requested` |
| `subject` | TEXT | short human-readable label for the queue row |
| `confidence` | FLOAT NULL | shown in the queue if the producing employee supplied one |
| `context` | JSONB | kind-specific payload: for `sdr_outreach_message`, the message content/preview and campaign/message ids it maps back to; for `bds_escalation`, the escalation reason and assignment reference |
| `requested_by` | TEXT NULL | employee/system identifier that raised it |
| `resolved_by` | UUID NULL FK → `users.id` | operator who decided |
| `resolved_at` | TIMESTAMPTZ NULL | |
| `resolution_note` | TEXT NULL | edit rationale / rejection reason / retry instruction |
| `created_at` / `updated_at` | TIMESTAMPTZ | |

State transitions: `pending → approved` (triggers the underlying action, e.g. send),
`pending → edited` (records edited content in `context`, then behaves as approved),
`pending → rejected` (terminal, no action), `pending → retry_requested` (signals the producing
employee's pipeline to regenerate; returns to `pending` once regenerated).

## Notification (new)

Internal, operator-facing only — never sent to an external party.

| Column | Type | Notes |
|---|---|---|
| `id` | UUID PK | |
| `employee_id` | TEXT NULL FK → `digital_employees.id` | null for platform-level notifications (e.g. an employee failed to register) |
| `kind` | TEXT | `send_failed` \| `approval_pending` \| `registration_failed` \| ... (extensible) |
| `severity` | TEXT | `info` \| `warning` \| `critical` |
| `message` | TEXT | operator-facing text, plain language (Constitution: no internal terminology) |
| `context` | JSONB NULL | link back to the originating approval/message/employee |
| `read_at` | TIMESTAMPTZ NULL | null = unread |
| `created_at` | TIMESTAMPTZ | |

Fed by: the Approval Engine (new pending approvals), the Gmail send path (failures), and the
Employee Registry (registration failures — satisfies spec edge case: a malformed employee must
not silently disable itself).

## Relationships

```
DigitalEmployee 1───* Approval
DigitalEmployee 1───* Notification
Approval        1───1 Notification   (an approval-pending notification references its approval)
User             1───* Approval      (resolved_by)
```
