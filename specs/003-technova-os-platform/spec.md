# Feature Specification: TechNova OS v1 — Modular Monolith Platform

**Feature Branch**: `003-technova-os-platform`
**Created**: 2026-07-23
**Status**: Draft
**Input**: User description: "TechNova OS v1 — Modular Monolith Platform. Merge BDS-001 (Business Discovery Specialist) and SDR-002 (Sales Development Representative), currently two semi-independent projects held together by sys.path hacks and a cross-repo frontend alias, into one production-quality Digital Workforce Operating System: one FastAPI backend, one Next.js dashboard, coordinated by an Employee Runtime with an auto-discovering Employee Registry (no hardcoded nav or employee lists — adding Employee #3 should require only a blueprint + prompts + config + registration). Deliver: Employee Registry, unified cross-employee Approval Center, shared services (Memory, WebSocket/EventBus, Notification, Approval Engine, LLM provider, Report Engine), Sandbox/Test Mode defaulting to safe, reliable Gmail sending with visible failure states and retry, completed follow-up-sequence automation, global exception handling, frontend error states, and local Docker Compose (Postgres + Redis + Worker + API + Frontend)."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - One dashboard, every digital employee (Priority: P1)

The operator opens a single dashboard and sees every digital employee currently on staff — their status, mission, current assignment, current stage, and health — without needing to know which underlying codebase or process produced that employee. Today this requires reasoning about two separate projects held together by workarounds; the operator should never need to know that distinction exists.

**Why this priority**: This is the platform's entire premise ("controlled by a single dashboard"). Without it, TechNova OS is still two products wearing one skin.

**Independent Test**: Log in once, land on the dashboard, and confirm both BDS-001 and SDR-002 appear as first-class entries with live status — no separate URLs, no separate logins, no page that only half-works because it assumes one employee.

**Acceptance Scenarios**:

1. **Given** the operator is logged in, **When** they open the dashboard home, **Then** they see a status card for every currently-registered digital employee (name, mission, status, current assignment/stage).
2. **Given** a digital employee is mid-assignment, **When** the operator opens that employee's page, **Then** they see overview, current stage, progress, recent activity, performance, memory summary, generated outputs, and logs in one place.
3. **Given** the operator navigates the sidebar, **When** they compare it against the list of currently active employees, **Then** every active employee has a corresponding nav entry and no entry exists for an employee that isn't registered.

---

### User Story 2 - One approval queue decides what reaches real people (Priority: P1)

The operator reviews all AI-generated work awaiting a human decision — an SDR outreach email, a BDS-001 escalation, or any future employee's output — from one queue, with enough context (who, why, confidence, preview) to decide. Nothing reaches a real client, and no internal escalation goes unnoticed, without passing through this queue.

**Why this priority**: This is the trust boundary of the entire system — the one place a human stands between "AI drafted this" and "a real person received this." It must not be split per-employee, or an operator monitoring one queue can miss something waiting in another.

**Independent Test**: Trigger a pending approval from each employee type; confirm both appear in the same queue, each decision (approve/edit/reject/retry) is recorded, and only an explicit approval results in the underlying action actually happening.

**Acceptance Scenarios**:

1. **Given** an outreach message and a business escalation are both awaiting a decision, **When** the operator opens the Approval Center, **Then** both appear in the same list, distinguishable by which employee raised them.
2. **Given** the operator approves an item, **When** the approval is recorded, **Then** the corresponding real-world action (e.g., sending an email) is triggered — and not before.
3. **Given** the operator rejects or requests a retry, **When** that decision is recorded, **Then** no external action occurs and the employee's pipeline reflects the decision (e.g., regenerates, or stops).

---

### User Story 3 - Nothing reaches a real client by accident, and nothing fails silently (Priority: P1)

The operator can trust that (a) while the system is in sandbox/test mode, no real email or message can leave the building no matter what else goes wrong, and (b) once armed for real sending, if a send fails, the operator finds out — on the dashboard, not by noticing a client never replied.

**Why this priority**: A digital workforce that can silently fail to act, or silently act when it shouldn't, is worse than no automation at all — it erodes the one thing that makes delegating to it safe.

**Independent Test**: With sandbox mode on, attempt to send a real client an approved message and confirm it is intercepted, logged, and clearly labeled as a sandboxed send, not a real one. Separately, force a send failure and confirm it surfaces as a visible, actionable state on the dashboard rather than only in a log file.

**Acceptance Scenarios**:

1. **Given** sandbox mode is on (the default), **When** an approved message would normally send to a real client, **Then** the system does not contact the real client and clearly marks the attempt as sandboxed.
2. **Given** sandbox mode is explicitly turned off for real operation, **When** a send fails (expired credentials, provider error, rate limit), **Then** the affected item is marked failed with a reason, and the operator is notified on the dashboard, with the option to retry.
3. **Given** an approved multi-step outreach sequence, **When** the first message sends successfully, **Then** subsequent scheduled follow-ups in that sequence are actually sent on schedule, not merely generated and left pending.

---

### User Story 4 - Adding Employee #3 doesn't touch the platform (Priority: P2)

An engineer (or the operator, later, via configuration) can introduce a new digital employee — its mission, prompts, skills, and configuration — and have it appear in the dashboard, participate in the approval queue, and use the shared services (memory, notifications, reporting) without editing dashboard navigation code, approval-queue code, or any other employee's code.

**Why this priority**: This is what makes "digital workforce" a platform instead of a one-off integration project each time headcount grows. It's P2, not P1, because the platform must work correctly for the two employees that exist today before this is provable — but the architecture has to support it from day one, not be retrofitted later.

**Independent Test**: Register a minimal placeholder employee (metadata only, no real capabilities) and confirm it appears in the dashboard nav and employee list with zero changes to any file outside that employee's own definition.

**Acceptance Scenarios**:

1. **Given** a new employee is registered with the platform, **When** the dashboard next loads, **Then** it appears in navigation and the employee list automatically.
2. **Given** the new employee is later deactivated, **When** the dashboard loads, **Then** it disappears from active navigation without code changes.

---

### User Story 5 - The whole platform runs locally with one command (Priority: P3)

The operator (or a future engineer) starts the entire platform — dashboard, backend, database, background workers — with a single command on their own machine, without manually starting multiple services in the right order or hand-installing dependencies per project.

**Why this priority**: Directly enables daily personal use and safe local testing before anything reaches a real client. Lower priority than the trust and unification stories because it's an operability concern, not a correctness one — but still required for this to be usable day-to-day.

**Independent Test**: From a clean checkout with only the platform's container tooling installed, run the single start command and reach a working, logged-in dashboard.

**Acceptance Scenarios**:

1. **Given** a clean environment, **When** the operator runs the single start command, **Then** the database, background worker, backend, and dashboard all start and become reachable without further manual steps.
2. **Given** the platform is running locally, **When** the operator stops and restarts it, **Then** previously scheduled background work (e.g., a pending follow-up send) is not lost.

---

### Edge Cases

- What happens when two employees' outputs need approval at the same time and the operator only acts on one — does the other stay visibly pending, or get lost?
- How does the system behave if a new employee's registration is malformed (e.g., missing required metadata) — does it fail loudly and leave the rest of the platform running, or does it take the whole dashboard down?
- What happens when sandbox mode is toggled off mid-session while messages are already queued for send — do already-queued items get swept up as real sends unexpectedly?
- How does the system handle a background worker outage — do scheduled sends (follow-up sequences, weekly reports) silently not happen, or does the operator see a clear "these are behind schedule" signal?
- What happens when an approval decision is made on an item that has since become stale (e.g., the underlying assignment was cancelled, or the client data changed)?
- How does the dashboard behave if the backend is unreachable — blank page, or a clear connection-lost state with retry?

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The platform MUST present one authenticated dashboard through which the operator manages every digital employee — no employee's functionality may require a separate application, URL, or login.
- **FR-002**: The platform MUST maintain a registry of digital employees (id, name, mission, status, capabilities, current assignment, current stage, health, version) that the dashboard renders navigation and employee listings from automatically — navigation and employee lists MUST NOT be hardcoded per employee.
- **FR-003**: Each employee's dashboard page MUST show: overview, status, mission, current assignment, current stage, progress, recent activity, performance, memory summary, generated outputs, logs, and pending approvals (if any).
- **FR-004**: The platform MUST provide one Approval Center listing every pending human decision across all employees (not a separate approval page per employee), showing employee, reason, confidence, and a preview of the content for each item.
- **FR-005**: For each pending approval, the operator MUST be able to approve, edit-then-approve, reject, or request a retry/regeneration.
- **FR-006**: An approval decision MUST be the only path by which an AI-generated output reaches a real external recipient — no employee may send or act on external parties without a recorded human approval.
- **FR-007**: The platform MUST support a sandbox/test mode that is enabled by default; while enabled, no action that would reach a real external party (e.g., sending an email) may actually do so, and every sandboxed attempt MUST be clearly labeled as such wherever the operator can see it.
- **FR-008**: Leaving sandbox mode MUST be an explicit, visible operator action, not an implicit side effect of any other setting or code path.
- **FR-009**: When an approved outbound action fails (e.g., email delivery failure), the platform MUST record the failure with a reason, make it visible to the operator on the dashboard, and allow a retry — a failure MUST NOT be observable only in a backend log.
- **FR-010**: Multi-step outreach sequences (an initial message plus scheduled follow-ups) MUST execute automatically once approved and scheduled — generating a follow-up without ever sending it does not satisfy this requirement.
- **FR-011**: The platform MUST NOT contain duplicated implementations of the same underlying capability (e.g., two separate memory systems, two separate real-time update mechanisms) across employees — shared capabilities MUST be implemented once and used by every employee that needs them.
- **FR-012**: Registering a new digital employee MUST NOT require modifying the dashboard's navigation, the Approval Center, or another employee's code — only the new employee's own definition (metadata, prompts, skills, configuration).
- **FR-013**: An employee that fails to register correctly (e.g., malformed configuration) MUST NOT prevent the rest of the platform, or other employees, from starting and operating normally; the failure MUST be visible to the operator.
- **FR-014**: Any unhandled backend error MUST be presented to the operator as a clear, actionable message — never as a raw internal error or stack trace.
- **FR-015**: Any dashboard screen that loads data from the backend MUST have a visible error/retry state when that data fails to load — a failed load MUST NOT render as a blank or silently-empty screen.
- **FR-016**: The entire platform (database, background worker, backend, dashboard) MUST be startable in a local environment with a single command, with no manual multi-step bring-up sequence.
- **FR-017**: Background/scheduled work (follow-up sends, periodic reports, inbox polling) MUST survive a restart of the platform without silently losing pending work.
- **FR-018**: All operator-facing content (dashboard copy, error messages, approval previews) MUST describe outcomes in terms the operator recognizes (e.g., "message failed to send — retry?") rather than internal system terminology.

### Key Entities

- **Digital Employee**: A registered unit of work with an identity, mission, responsibilities, current status/assignment/stage, health, and version. BDS-001 and SDR-002 are the first two; the registry must support more without structural change.
- **Assignment**: A unit of work given to a digital employee (e.g., a research assignment, an outreach campaign), with a lifecycle of stages and a current status.
- **Approval**: A pending or resolved human decision on a piece of AI-generated output, tied to the employee and assignment that produced it, carrying a confidence signal, a preview of the content, and a resolution (approved/edited/rejected/retried) with who decided and when.
- **Generated Output**: The artifact an employee produces for human review or as a final deliverable (a report, an outreach message, a sequence step, an escalation).
- **Notification**: An internal, operator-facing signal raised by the platform (e.g., a send failure, a new approval, an employee registration failure) — distinct from any external, client-facing communication.
- **Memory Record**: Information a digital employee has learned or produced that persists across assignments (episodic/semantic/working/long-term), summarized per employee on its dashboard page.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The operator can assess the status of every digital employee within one dashboard visit, with zero navigation to a separate application or tool.
- **SC-002**: 100% of outbound, client-facing actions are gated by a recorded human approval; zero real external sends occur while sandbox mode is enabled, verified by attempting one under test conditions.
- **SC-003**: When an approved send fails, the operator can see that failure on the dashboard without consulting a log file, every time it happens.
- **SC-004**: A new digital employee can be introduced and appear correctly in the dashboard without any change to shared dashboard, navigation, or approval-center code — verified by adding one placeholder employee end-to-end.
- **SC-005**: The full local environment reaches a usable, logged-in dashboard from a single start command, consistently, without manual intervention.
- **SC-006**: Zero unhandled backend errors reach the operator as raw stack traces during normal operation.
- **SC-007**: A multi-step outreach sequence that is approved results in all of its scheduled touches actually being sent on schedule, not just the first.
