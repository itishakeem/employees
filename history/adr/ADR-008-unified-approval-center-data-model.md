# ADR-008: Unified Approval Center Data Model

- **Status:** Accepted
- **Date:** 2026-07-23
- **Feature:** 003-technova-os-platform
- **Context:** Two independent, incompatible approval mechanisms exist today. SDR-002 approves individual `outreach_messages` rows via `sdr_api/routers/approvals.py`, surfaced in a per-campaign UI (`ApprovalActions.tsx`). BDS-001 has an escalation concept, but `GET /api/escalations` (`api/routers/escalations.py`) queries a table named `escalations` that was never created — only `escalation_records` exists, with different column names (`resolved_at` timestamp, not a `resolved` boolean) — so the endpoint hard-fails, and `analytics.py`'s `_safe_count` silently swallows that same failure into a fake `0`, meaning the dashboard has been reporting zero escalations regardless of how many actually exist. There is no BDS-001 approval UI at all. An operator relying on "check the approval queue" today would need to know to check two different, differently-shaped places — and one of them is currently broken.

## Decision

**Cluster: Unified `approvals` Table + Single `/api/approvals` Surface + Single Approval Center UI**

- One `approvals` table, not one per employee or one per approval type: `id`, `employee_id` (FK → `digital_employees.id`), `kind` (discriminator, e.g. `bds_escalation` | `sdr_outreach_message`, extensible without a schema migration per new kind), `status` (`pending`/`approved`/`edited`/`rejected`/`retry_requested`), `subject`, `confidence`, `context` (JSONB, kind-specific payload), `requested_by`, `resolved_by`, `resolved_at`, `resolution_note`, timestamps.
- One backend service (`backend/shared/approvals.py`) and one REST surface (`GET /api/approvals`, `POST /api/approvals/{id}/decision`) that every employee's pipeline calls into, rather than each employee owning its own approval table and endpoints.
- `GET /api/escalations` is retired in favor of querying `approvals WHERE kind = 'bds_escalation'` — this fixes the dead-table bug as a side effect of the unification rather than as a separate patch.
- One frontend surface, `frontend/src/app/(dashboard)/approvals/`, replacing the per-campaign `ApprovalActions` pattern as the primary review surface (the component itself can still be reused inside an item's detail view).

This is codified as Constitution v1.2.0, Part IV, Principle XV (One Approval Center), and generalizes the existing Part III Principle VIII (Human-Gated Sending) from an SDR-002-only rule to a platform-wide one.

## Consequences

### Positive

- An operator has exactly one place to look for anything awaiting a decision, regardless of which employee raised it — directly serves the "single dashboard" requirement and closes the specific failure mode (missing one queue while watching another) named in spec.md's edge cases.
- Fixes the `GET /api/escalations` bug without a standalone patch, since the endpoint is retired rather than repaired in place.
- New employees get approval-queue participation for free by writing rows with a new `kind` value — no new table, endpoint, or UI page required.
- A single audit trail (`resolved_by`, `resolved_at`, `resolution_note`) covers every kind of human decision made on the platform, which the constitution's compliance-review requirement (Part I, Principle VI; Governance, Compliance Review) benefits from directly.

### Negative

- `context` being JSONB trades schema-level type safety for flexibility — a malformed payload for a given `kind` is a runtime problem, not a migration-time one. Mitigated by each employee's own blueprint code being responsible for writing/reading its own `kind`'s `context` shape; the shared table itself does not need to understand it.
- Existing SDR-002 approval call sites (`sdr_api/routers/approvals.py`, `ApprovalActions.tsx`) must be migrated to the new table/endpoint rather than left alone — this is Phase 3 scope, not free.
- A single table serving all approval kinds means a bug in the shared approval service has cross-employee blast radius, versus a bug isolated to one employee's own table today. Accepted: the alternative (per-employee tables) already produced the exact "escalations" bug this ADR fixes, so the isolation was not actually protective in practice.

## Alternatives Considered

- **One approval table per employee** (status quo, extended to give BDS-001 a working one): rejected — directly violates Principle XV, requires a new table and UI page for every future employee, and is the pattern that produced the current `GET /api/escalations` bug in the first place.
- **Fully generic EAV (entity-attribute-value) approval schema**: rejected — the set of approval kinds is small and known (currently 2, a handful more foreseeable); EAV's flexibility isn't needed and its query complexity is a real cost. JSONB `context` gets equivalent flexibility with plain SQL queryability on the common columns.
- **Keep escalations and outreach approvals separate but put both behind one frontend page that queries two endpoints**: rejected — this fixes the UI symptom but leaves the actual duplicated-implementation problem (two backend approval mechanisms, two data models) that Principle XIII also prohibits; a future third approval kind would still need its own table and endpoint.

## References

- Feature Spec: specs/003-technova-os-platform/spec.md (User Story 2; FR-004, FR-005, FR-006)
- Implementation Plan: specs/003-technova-os-platform/plan.md (Phase 3, Phase 5)
- Data Model: specs/003-technova-os-platform/data-model.md ("Approval (new, unified)")
- Contracts: specs/003-technova-os-platform/contracts/unified-approval-output.json, unified-approval-decision-request.json
- Research: specs/003-technova-os-platform/research.md ("Unified approvals data model")
- Constitution: .specify/memory/constitution.md v1.2.0, Part IV Principle XV; Part III Principle VIII
- Related ADRs: ADR-007 (Modular Monolith Platform with Employee Registry — `employee_id` FK depends on the registry this ADR builds on), ADR-006 (SDR-002 Inbox Reply Handling Strategy — its own approval gate for AI-drafted replies should migrate onto this same table in a later phase rather than remain a third parallel mechanism)
