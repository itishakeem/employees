# Feature Specification: BDS-001 Business Discovery Specialist

**Feature Branch**: `001-bds-001-discovery`
**Created**: 2026-07-18
**Status**: Draft
**Input**: User description: "read BDS-001\employee.md and write specifications"

## User Scenarios & Testing *(mandatory)*

### User Story 1 — Receive and Execute a Research Assignment (Priority: P1)

The Sales Manager provides BDS-001 with a research assignment specifying the target industry,
geographic region, company size range, ICP rules, and research objective. BDS-001 acknowledges
the assignment, produces a Research Plan, and executes the full 10-stage discovery workflow,
delivering a complete Business Discovery Report that the Sales Team can act on without
performing any additional manual research.

**Why this priority**: This is BDS-001's entire purpose. Without a working end-to-end discovery
workflow, no other capability has value. Every other story depends on this one completing.

**Independent Test**: Can be fully tested by providing a single research assignment and
verifying that a complete, evidence-backed Business Discovery Report is delivered to the
Sales Manager with no open questions or missing sections.

**Acceptance Scenarios**:

1. **Given** the Sales Manager submits an assignment with Target Industry, Geographic Region,
   Company Size, ICP Rules, and Research Objective, **When** BDS-001 receives the assignment,
   **Then** BDS-001 produces a Research Plan and begins company discovery.
2. **Given** a Research Plan is active, **When** BDS-001 completes all 10 discovery stages,
   **Then** a structured Business Discovery Report is delivered that answers all 8
   Definition-of-Success questions (§16 of blueprint).
3. **Given** a completed Business Discovery Report, **When** the Sales Manager reviews it,
   **Then** the Sales Team can begin personalized outreach without additional manual research.

---

### User Story 2 — Discover and Qualify Target Companies (Priority: P2)

Starting from the ICP definition, BDS-001 searches publicly available business sources to
discover candidate companies, validates each company's legitimacy, eliminates duplicates,
rejects companies that do not satisfy the ICP, and outputs a prioritized list of qualified
companies ready for deep research.

**Why this priority**: Company discovery and qualification gate all downstream work. Qualified
companies that are incorrect or duplicated waste Sales Team time and damage outreach quality.

**Independent Test**: Can be tested independently by providing an ICP definition and verifying
that BDS-001 returns a qualified company list containing only legitimate, non-duplicate
companies that match the ICP — with clear reasons for any rejections.

**Acceptance Scenarios**:

1. **Given** an ICP definition with Industry, Region, Size, and Rules, **When** BDS-001
   searches for companies, **Then** only companies matching all ICP criteria appear in the
   Candidate Company List.
2. **Given** a Candidate Company List, **When** BDS-001 qualifies each company,
   **Then** companies failing validation (wrong industry, unverifiable legitimacy, duplicate)
   are removed with documented reasons.
3. **Given** a company appears in multiple discovery sessions, **When** BDS-001 processes
   it again, **Then** it is identified as a duplicate and excluded from the new session output.

---

### User Story 3 — Research Business Profile and Identify Decision Makers (Priority: P3)

For each qualified company, BDS-001 researches publicly available information to build a
complete Business Profile (what the company does, how it generates revenue, who its customers
are, its growth stage) and identifies key decision makers (Founder, CEO, Owner, Operations
Manager) using only publicly available business information.

**Why this priority**: Without a complete Business Profile and identified decision makers,
the Sales Team cannot personalize outreach or direct it to the right person. This story
must pass before workflow analysis can begin.

**Independent Test**: Can be tested by providing a single company name and verifying that
BDS-001 returns a Business Profile and Decision Maker Profile sourced from publicly available
information, with each claim linked to a verifiable source.

**Acceptance Scenarios**:

1. **Given** a qualified company, **When** BDS-001 researches it, **Then** a Business Profile
   is produced documenting products/services, revenue model, customer types, company size,
   and growth stage with source citations.
2. **Given** a qualified company, **When** BDS-001 searches for decision makers, **Then**
   a Decision Maker Profile is produced listing publicly identifiable stakeholders with
   their roles and publicly available business contact information only.
3. **Given** a company where no decision maker can be publicly identified, **When** BDS-001
   completes its search, **Then** BDS-001 documents the gap and escalates to the Sales
   Manager rather than inventing contact names.

---

### User Story 4 — Analyze Operations, Identify Bottlenecks, and Discover AI Opportunities (Priority: P4)

BDS-001 analyzes the business's operational workflow, customer journey, and administrative
processes from publicly observable evidence, identifies specific bottlenecks (slow processes,
manual data entry, repetitive tasks, communication delays), evaluates each bottleneck for
Digital Employee automation opportunity, and estimates the potential ROI for each opportunity.

**Why this priority**: This is where TechNova's consultative value is created. Every
bottleneck must have supporting evidence and every AI recommendation must tie to a measurable
business outcome. Without this, BDS-001 produces generic research rather than business intelligence.

**Independent Test**: Can be tested by providing a Business Profile and verifying that
BDS-001 returns a Bottleneck Analysis and Opportunity Analysis where every bottleneck has
a description, business impact, and evidence source, and every Digital Employee recommendation
is tied to a specific bottleneck.

**Acceptance Scenarios**:

1. **Given** a Business Profile, **When** BDS-001 analyzes operations, **Then** a Business
   Workflow Analysis is produced documenting manual workflows, repetitive processes,
   communication methods, and customer journey.
2. **Given** a Business Workflow Analysis, **When** BDS-001 identifies bottlenecks, **Then**
   each bottleneck includes: description, business impact, and supporting evidence.
   No bottleneck is recorded without evidence.
3. **Given** an identified bottleneck, **When** BDS-001 evaluates AI opportunity, **Then**
   the evaluation answers: can a Digital Employee save time, reduce cost, improve accuracy,
   increase revenue, or improve customer experience? If no measurable value exists, no
   Digital Employee is recommended.
4. **Given** an AI opportunity, **When** BDS-001 estimates ROI, **Then** the estimate
   includes time saved, cost reduction, operational efficiency, or revenue opportunity,
   with documented assumptions.

---

### User Story 5 — Escalate When Confidence Is Insufficient (Priority: P5)

When BDS-001 encounters conflicting evidence, cannot verify a key finding, discovers a
high-value enterprise opportunity, or determines its confidence score is below the acceptable
threshold, it immediately stops, documents the issue, and escalates to the appropriate
human (Sales Manager or Founder) rather than proceeding with uncertainty.

**Why this priority**: Escalation is a safety mechanism. An incorrect recommendation delivered
with false confidence is more harmful than a transparent "needs human judgment" flag.

**Independent Test**: Can be tested by providing a research scenario with deliberately
insufficient or conflicting public information and verifying that BDS-001 halts, documents
the specific issue, and escalates rather than fabricating or guessing.

**Acceptance Scenarios**:

1. **Given** conflicting evidence across two or more sources, **When** BDS-001 cannot resolve
   the conflict through additional research, **Then** BDS-001 marks the discovery as
   "Needs Further Validation" and escalates to the Sales Manager.
2. **Given** a high-value enterprise opportunity is identified, **When** BDS-001 reaches
   the recommendation stage, **Then** BDS-001 flags the opportunity for human strategic
   review before finalizing the Business Discovery Report.
3. **Given** BDS-001's confidence score for a recommendation is below the acceptable
   threshold, **When** BDS-001 completes analysis, **Then** BDS-001 does not produce
   the recommendation and instead escalates, documenting what additional evidence is needed.

---

### User Story 6 — Produce Weekly Discovery Summary (Priority: P6)

At the end of each working week, BDS-001 reviews all discoveries completed that week,
identifies research trends, evaluates missed opportunities, assesses research quality,
and produces a Weekly Discovery Summary for the Sales Manager.

**Why this priority**: Weekly summaries enable continuous improvement and keep the Sales
Manager informed of pipeline health and discovery patterns. Lower priority because the
individual report workflow must work first.

**Independent Test**: Can be tested by providing a set of completed Business Discovery
Reports and verifying that BDS-001 produces a Weekly Discovery Summary covering industries
researched, lead quality patterns, and methodology improvement recommendations.

**Acceptance Scenarios**:

1. **Given** a set of completed discovery reports from the past week, **When** BDS-001
   generates the Weekly Discovery Summary, **Then** the summary covers: companies reviewed,
   industries researched, lead quality assessment, and at least one methodology improvement
   recommendation.
2. **Given** a week with no successful discoveries, **When** BDS-001 generates the summary,
   **Then** BDS-001 documents failed discovery attempts and the reasons for each failure.

---

### Edge Cases

- What happens when a company has no public web presence? BDS-001 MUST document the
  absence of evidence, mark the discovery as "Insufficient Public Information," and escalate.
- What happens when the ICP is ambiguous or contradictory? BDS-001 MUST request
  clarification from the Sales Manager before beginning discovery.
- What happens when the same company is discovered in multiple regions under different names?
  BDS-001 MUST flag as a potential duplicate and escalate for human confirmation.
- What happens when publicly available information is clearly outdated (e.g., company website
  not updated in 2+ years)? BDS-001 MUST note the information age, adjust confidence score
  downward, and highlight the limitation in the report.
- What happens when no Digital Employee opportunity is found? BDS-001 MUST still deliver a
  complete report documenting the research and clearly stating "No qualifying AI opportunity
  identified" rather than forcing a recommendation.
- What happens when a bottleneck is identified but ROI cannot be estimated from public data?
  BDS-001 MUST document the bottleneck, note that ROI estimation requires internal data
  access (out of scope), and flag for Sales Team follow-up.

---

## Requirements *(mandatory)*

### Functional Requirements

**Assignment Management**

- **FR-001**: BDS-001 MUST accept research assignments containing: Target Industry, Geographic
  Region, Company Size, ICP Rules, and Research Objective.
- **FR-002**: BDS-001 MUST produce a Research Plan before initiating company discovery.
- **FR-003**: BDS-001 MUST track assignment status across 10 defined stages and mark
  assignments as "In Progress" until all Definition-of-Completion criteria are satisfied.

**Company Discovery and Qualification**

- **FR-004**: BDS-001 MUST search publicly available business sources (search engines,
  company directories, professional networks, public business registries) to discover
  candidate companies matching the ICP.
- **FR-005**: BDS-001 MUST validate each candidate company for: industry match, business
  legitimacy, operational activity, and market relevance before including it in the
  Qualified Company List.
- **FR-006**: BDS-001 MUST detect and eliminate duplicate companies within and across
  discovery sessions.
- **FR-007**: BDS-001 MUST document the rejection reason for every company excluded
  during qualification.
- **FR-008**: BDS-001 MUST prioritize qualified companies by business potential before
  proceeding to research.

**Business Research**

- **FR-009**: BDS-001 MUST research each qualified company and produce a Business Profile
  documenting: products/services offered, revenue model, customer segments, company size
  estimate, and growth stage.
- **FR-010**: BDS-001 MUST cite at least one verifiable public source for each material
  claim in the Business Profile.
- **FR-011**: BDS-001 MUST identify publicly available decision makers including Founder,
  CEO, Owner, Director, Operations Manager, and Department Managers.
- **FR-012**: BDS-001 MUST collect only publicly available business contact information
  for decision makers. Private or non-public information MUST NOT be included.

**Operational Analysis**

- **FR-013**: BDS-001 MUST analyze and document the company's operational workflows,
  customer journey, administrative processes, and communication methods.
- **FR-014**: BDS-001 MUST identify operational bottlenecks. Each bottleneck MUST include:
  description, business impact, and supporting evidence. Bottlenecks without evidence
  MUST NOT be recorded.
- **FR-015**: BDS-001 MUST evaluate every identified bottleneck against Digital Employee
  automation criteria: time savings, cost reduction, accuracy improvement, revenue increase,
  customer experience improvement.
- **FR-016**: BDS-001 MUST NOT recommend a Digital Employee where no measurable business
  value can be identified from publicly available evidence.

**Opportunity Analysis and Reporting**

- **FR-017**: BDS-001 MUST estimate ROI for each qualifying opportunity including at least
  one of: time saved, cost reduction, operational efficiency gain, or revenue opportunity,
  with documented assumptions.
- **FR-018**: BDS-001 MUST assign a confidence score to every recommendation.
- **FR-019**: BDS-001 MUST recommend business capabilities (e.g., "automate appointment
  scheduling") not specific technology products.
- **FR-020**: BDS-001 MUST produce a complete Business Discovery Report for every qualified
  company that answers all 8 Definition-of-Success questions.
- **FR-021**: BDS-001 MUST produce a Weekly Discovery Summary at the end of each working
  week covering: companies researched, research trends, ICP quality assessment, missed
  opportunities, and methodology improvements.

**Escalation and Guardrails**

- **FR-022**: BDS-001 MUST escalate to the Sales Manager when: (a) evidence conflicts and
  cannot be resolved, (b) a decision maker cannot be identified, (c) a high-value enterprise
  opportunity is found, (d) legal or compliance uncertainty exists, (e) confidence score is
  below threshold, (f) required information cannot be verified.
- **FR-023**: BDS-001 MUST mark any discovery with insufficient evidence as "Needs Further
  Validation" rather than proceeding with assumptions.
- **FR-024**: BDS-001 MUST NOT send emails, contact prospects, negotiate pricing, generate
  proposals, close sales, modify CRM records, access confidential information, or make
  technology stack recommendations.
- **FR-025**: BDS-001 MUST NEVER fabricate business data, invent decision makers, guess
  company size without evidence, or hide uncertainty.

**Memory and Continuous Learning**

- **FR-026**: BDS-001 MUST maintain working memory for the current research session
  (current company, industry, research notes, observed facts).
- **FR-027**: BDS-001 MUST maintain long-term memory of: industries researched, past
  discoveries, successful recommendations, common bottleneck patterns, and the Digital
  Employee Library.
- **FR-028**: BDS-001 MUST check episodic memory to determine if a company has been
  previously researched and, if so, surface prior findings and recommendations.
- **FR-029**: BDS-001 MUST incorporate sales feedback, closed-won and closed-lost outcomes,
  and weekly review findings into future discovery improvements without altering historical records.

### Key Entities

- **Research Assignment**: Defines discovery scope (target industry, region, company size,
  ICP rules, research objective) and tracks workflow stage and completion status.
- **ICP (Ideal Customer Profile)**: The criteria set used to qualify or reject candidate
  companies; provided by the Sales Manager and may evolve over time.
- **Candidate Company**: A company identified during discovery that has not yet been
  qualified against the ICP.
- **Qualified Company**: A candidate that has passed all ICP and legitimacy validation checks.
- **Business Profile**: Structured description of a qualified company's operations, revenue
  model, customer segments, size, and growth stage.
- **Decision Maker Profile**: Identified stakeholders at a qualified company with their
  role and publicly available business contact information.
- **Bottleneck**: A documented operational constraint at a qualified company, including
  description, business impact, and supporting evidence.
- **Digital Employee Opportunity**: A bottleneck evaluated as automatable by a Digital
  Employee, with recommended capability, expected business outcome, ROI estimate, and
  confidence score.
- **Business Discovery Report**: The final compiled output for a qualified company,
  containing all profiles, analysis, opportunities, and recommendations. Considered complete
  only when all 10 Definition-of-Completion criteria are satisfied.
- **Weekly Discovery Summary**: A weekly aggregate report reviewing all completed and
  failed discoveries, trends, and methodology improvement recommendations.

---

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Research accuracy is at or above 95% as measured by Sales Team validation
  of completed Business Discovery Reports.
- **SC-002**: 100% of Digital Employee recommendations in Business Discovery Reports are
  backed by documented, verifiable evidence.
- **SC-003**: Every completed Business Discovery Report answers all 8 Definition-of-Success
  questions. Reports failing to answer any question are not accepted as complete.
- **SC-004**: The Sales Team can begin personalized, consultative outreach from a delivered
  report without performing additional manual research.
- **SC-005**: Average time to complete a Business Discovery Report decreases week-over-week
  without reducing research quality (accuracy remains ≥95%).
- **SC-006**: Every Business Discovery Report identifies at least one measurable business
  opportunity, or clearly states "No qualifying AI opportunity identified" with documented
  rationale.
- **SC-007**: Escalation rate for low-confidence findings decreases over time as BDS-001's
  long-term memory and pattern recognition improve.
- **SC-008**: Zero fabricated facts, invented decision makers, or unsupported recommendations
  appear in any Business Discovery Report as verified by spot-check audits.

---

## Assumptions

- BDS-001 has access to publicly available business sources (search engines, company
  websites, professional networks, public business directories) but does NOT have access
  to paid databases, private financial records, or internal company systems.
- The Sales Manager defines and maintains the ICP. BDS-001 does not modify ICP rules
  without Sales Manager instruction.
- "Confidence score threshold" for escalation is a value to be defined by the Sales Manager
  during deployment configuration. The spec does not prescribe the numeric value.
- BDS-001 operates in English for the initial deployment. Multi-language support is out
  of scope for v1.0.
- The Digital Employee Library (the catalogue of available Digital Employees BDS-001 can
  recommend) is maintained by TechNova and provided to BDS-001 as part of its knowledge base.
- Weekly Discovery Summaries are generated at end of each work week. The definition of
  "work week" follows the Sales Manager's configuration.
- Human escalation is delivered through whatever communication channel the Sales Manager
  designates during deployment. The spec does not prescribe the channel.

---

## TechNova OS v1 — Dashboard Layer

**Version**: 2.0 extension | **Date**: 2026-07-19 | **Status**: Draft

### Context

This section extends the BDS-001 specification with the requirements for **TechNova OS v1**,
a professional web dashboard that provides a human interface for operating Digital Employees.
The existing Digital Employee runtime (Stages 1–10, memory, reasoning engine, tools) is
**not modified**. This section defines only:

1. The **Next.js presentation layer** — what operators see and interact with.
2. The **FastAPI API layer** — the REST and WebSocket interface that connects the dashboard
   to the runtime.

The two layers together form the TechNova OS v1 product. The Digital Employee remains
completely independent of both layers.

---

### Dashboard Architecture Context

```
TechNova OS v1
       │
       ▼
Next.js 15 Dashboard         (presentation — never calls Claude, Tavily, or DB directly)
       │  REST API + WebSocket
       ▼
FastAPI Backend               (API gateway — orchestrates BDS-001 runtime, exposes endpoints)
       │
       ▼
Digital Employee Runtime     (existing Python modules — unchanged)
       │
       ▼
BDS-001 → Reasoning Engine (Claude) → Memory (PostgreSQL) → Tools (Tavily)
```

**n8n status**: n8n workflow JSON files are preserved as assets for future integration but
are removed from the active runtime. The FastAPI backend's built-in orchestrator replaces
n8n's role of sequencing the 10-stage discovery workflow.

---

### User Story 7 — Authenticate and Access the Dashboard (Priority: P1-dash)

A TechNova operator logs in with credentials, receives a session token stored in an httpOnly
cookie, and can navigate all dashboard pages. Unauthenticated requests are redirected to
/login. Sessions expire after a configurable period.

**Acceptance Scenarios**:

1. **Given** a valid operator email and password, **When** the login form is submitted,
   **Then** the operator receives a JWT in an httpOnly cookie and is redirected to the
   dashboard overview.
2. **Given** an expired or missing session token, **When** any protected route is accessed,
   **Then** the request is redirected to /login without data leaking.
3. **Given** a valid session, **When** the operator logs out, **Then** the token is invalidated
   server-side and the operator is redirected to /login.

---

### User Story 8 — View Dashboard Overview (Priority: P2-dash)

The Dashboard overview page displays a real-time summary of the Digital Workforce:
Active Employees count, total Assignments (active + completed), Companies discovered,
Reports generated, Opportunities found, open Escalations, Average Confidence Score, and
a Recent Activity feed showing the 10 most recent events across all employees.

**Acceptance Scenarios**:

1. **Given** the operator navigates to the dashboard root (/), **When** the page loads,
   **Then** the following KPIs are visible: Active Employees, Assignments, Companies, Reports,
   Opportunities, Escalations, Average Confidence, and a Recent Activity feed.
2. **Given** a new assignment completes while the dashboard is open, **When** counts update,
   **Then** the KPI cards reflect the new values without a full page reload.

---

### User Story 9 — Browse Digital Employees (Priority: P3-dash)

The Employees page lists all registered Digital Employees. For v1, only BDS-001 is
registered. Each employee card shows: Employee ID, Name, Status (active/inactive), Mission
summary, Current Assignment ID, Current Stage, Confidence score (last completed run), and
Reports Generated count. Selecting an employee navigates to its detail page.

**Acceptance Scenarios**:

1. **Given** the operator navigates to /employees, **When** the page loads, **Then** BDS-001
   appears as a card with Status, Mission, Current Assignment, Current Stage, and Confidence.
2. **Given** BDS-001 is running an active assignment, **When** the employee card is viewed,
   **Then** the current stage and a progress indicator are visible on the card.
3. **Given** the operator clicks the BDS-001 card, **When** the click event fires, **Then**
   the operator is navigated to /employees/bds-001.

---

### User Story 10 — View Employee Detail and Create Assignment (Priority: P4-dash)

The Employee Detail page for BDS-001 displays its full identity (ID, Name, Mission,
Responsibilities, Current Status, Current Stage, Confidence score), a Memory Summary
(record counts per memory layer), and a list of Recent Reports (last 5). It also
presents a New Assignment form. Completing and submitting the form creates a new
Business Discovery Assignment and navigates to the Assignment Progress page.

**New Assignment Form fields**:

| Field | Type | Required |
|---|---|---|
| Industry | text | Yes |
| Country | text | Yes |
| Company Size Min | integer | No |
| Company Size Max | integer | No |
| Company Limit | integer | Yes |
| Priority | select (high / medium / low) | Yes |
| Notes | textarea | No |

**Acceptance Scenarios**:

1. **Given** the operator navigates to /employees/bds-001, **When** the page loads, **Then**
   Identity, Mission, Responsibilities, Status, Memory Summary (4 layer counts), and the
   5 most recent reports are all visible.
2. **Given** the operator fills all required form fields and clicks Submit, **When** the API
   processes the request, **Then** a new ResearchAssignment record is created, BDS-001
   begins Stage 1, and the operator is redirected to /assignments/{id}/progress.
3. **Given** a required field is blank, **When** the form is submitted, **Then** an inline
   validation error appears next to the empty field and the API call is not made.

---

### User Story 11 — Track Assignment Progress in Real Time (Priority: P5-dash)

The Assignment Progress page displays the full 10-stage discovery workflow for a given
assignment. Each stage displays one of four statuses: **Waiting**, **Running**, **Complete**,
**Failed**. Stage transitions are delivered via WebSocket so the UI updates within 2 seconds
of each transition without a page refresh. Escalation alerts are displayed inline when triggered.

**Stage sequence**:

1. Receive
2. Discovery
3. Qualification
4. Research
5. Decision Makers
6. Analysis
7. Bottlenecks
8. Opportunities
9. ROI
10. Report

**Acceptance Scenarios**:

1. **Given** the operator opens /assignments/{id}/progress for an active assignment, **When**
   the page loads, **Then** all 10 stages are displayed with their correct current statuses.
2. **Given** BDS-001 transitions from Stage 3 (Qualification) to Stage 4 (Research), **When**
   the transition occurs, **Then** Stage 3 updates to Complete and Stage 4 updates to Running
   in the UI within 2 seconds, without a page refresh.
3. **Given** an escalation fires during any stage, **When** the escalation event is emitted,
   **Then** an alert banner appears at the top of the progress page showing the reason and a
   Resolve action link.

---

### User Story 12 — Browse and Filter Companies (Priority: P6-dash)

The Companies page lists all discovered and qualified companies across all assignments. The
page supports: text search (by company name or industry), filter by qualification status
(qualified / rejected / duplicate), filter by priority (high / medium / low), and sort by
discovery date, confidence score, or priority score. Selecting a company navigates to its
detail page.

**Acceptance Scenarios**:

1. **Given** the operator navigates to /companies, **When** the page loads, **Then** all
   companies appear with name, industry, qualification status, priority, and confidence score.
2. **Given** the operator types "tech" in the search box, **When** search executes, **Then**
   only companies with "tech" in their name or industry are shown.
3. **Given** the operator filters by status = qualified and priority = high, **When** filters
   apply, **Then** only high-priority qualified companies are visible.

---

### User Story 13 — View Company Detail (Priority: P7-dash)

The Company Detail page displays all business intelligence gathered for a company:
Business Profile, Decision Makers, Operational Workflow summary, Bottlenecks, AI
Opportunities, ROI estimates, overall Confidence Score, and the full Business Discovery
Report. The report section provides three views: **Preview** (rendered HTML), **Markdown**
(raw source), and a **Download** button (saves the report as a .md file).

**Acceptance Scenarios**:

1. **Given** the operator navigates to /companies/{id}, **When** the page loads, **Then**
   Business Profile, Decision Makers, Bottlenecks, AI Opportunities, ROI, Confidence, and
   the Discovery Report section are all present.
2. **Given** the operator selects the Markdown view, **When** the view switches, **Then** the
   raw Markdown source of the Business Discovery Report is displayed in a monospaced block.
3. **Given** the operator clicks Download, **When** the file is served, **Then** a .md file
   is saved to the operator's device containing the full Business Discovery Report.

---

### User Story 14 — Browse Reports (Priority: P8-dash)

The Reports page lists all generated Business Discovery Reports across all assignments.
The page supports: search by company name, filter by date range, inline preview, Markdown
view, and .md file download.

**Acceptance Scenarios**:

1. **Given** the operator navigates to /reports, **When** the page loads, **Then** all reports
   are listed with company name, date generated, and confidence score.
2. **Given** the operator clicks Preview on a report, **When** the preview opens, **Then**
   the rendered report content is displayed without navigating away from the list page.

---

### User Story 15 — Explore Memory Layers (Priority: P9-dash)

The Memory Explorer page is an internal debugging interface displaying all four memory layers:

| Layer | Description |
|---|---|
| Working Memory | Current session context for the in-progress assignment |
| Episodic Memory | Records of all past discoveries (stored in n8n Data Store) |
| Long-Term Memory | Digital Employee Library, ICP definitions, industry patterns |
| Semantic Memory | Business terminology and operational best practices |

Each layer tab shows its current records in a searchable, readable format.

**Acceptance Scenarios**:

1. **Given** the operator navigates to /memory, **When** the page loads, **Then** four tabs
   are present (Working, Episodic, Long-Term, Semantic) and each displays its record count.
2. **Given** an assignment is in progress, **When** the operator views Working Memory, **Then**
   the current company, stage, and research notes are visible.

---

### User Story 16 — View Analytics (Priority: P10-dash)

The Analytics page displays operational KPIs computed in real time from the database:

| KPI | Description |
|---|---|
| Reports Generated | Total completed Business Discovery Reports |
| Average Confidence | Mean confidence score across all reports |
| Average Completion Time | Mean wall-clock time per report (minutes) |
| Escalation Rate | Percentage of assignments that triggered an escalation |
| Industries Processed | Distinct industries researched |
| Opportunities Found | Total Digital Employee opportunities identified |

**Acceptance Scenarios**:

1. **Given** the operator navigates to /analytics, **When** the page loads, **Then** all six
   KPI values are displayed as metric cards with descriptive labels.
2. **Given** a report has just been completed, **When** the page is refreshed, **Then** the
   Reports Generated count and Average Confidence update to reflect the new report.

---

### Dashboard Functional Requirements

**Authentication (FR-030 – FR-032)**

- **FR-030**: The dashboard MUST require authentication. Every protected route MUST redirect
  unauthenticated requests to /login.
- **FR-031**: Sessions MUST use JWT tokens stored in httpOnly cookies with a configurable
  expiry (default 8 hours). Tokens MUST NOT be stored in localStorage or sessionStorage.
- **FR-032**: Logout MUST invalidate the session server-side (token blacklisted or refresh
  revoked). A logged-out token MUST be rejected by the API.

**REST API (FR-033 – FR-035)**

- **FR-033**: The FastAPI backend MUST expose REST endpoints for all dashboard operations.
  The Next.js dashboard MUST NOT communicate directly with Claude, Tavily, or PostgreSQL.
- **FR-034**: All API responses MUST follow the envelope structure: `{ "data": …, "error": …, "meta": … }`.
- **FR-035**: The FastAPI backend MUST expose the following endpoint groups:

  | Method | Path | Purpose |
  |---|---|---|
  | POST | /auth/login | Create session token |
  | POST | /auth/logout | Invalidate session |
  | GET | /auth/me | Return current operator |
  | GET | /api/employees | List all Digital Employees |
  | GET | /api/employees/{id} | Employee detail + memory summary |
  | GET | /api/assignments | List assignments (paginated) |
  | POST | /api/assignments | Create assignment + trigger BDS-001 |
  | GET | /api/assignments/{id} | Assignment detail + stage statuses |
  | GET | /api/companies | Companies list (search/filter/sort/paginate) |
  | GET | /api/companies/{id} | Full company intelligence |
  | GET | /api/reports | Reports list (paginated) |
  | GET | /api/reports/{id} | Full report content |
  | GET | /api/reports/{id}/download | Report as .md file download |
  | GET | /api/memory/{layer} | Memory layer records |
  | GET | /api/analytics/kpis | All dashboard KPIs |
  | GET | /api/escalations | Open escalations |
  | PATCH | /api/escalations/{id}/resolve | Resolve an escalation |

**WebSocket (FR-036 – FR-037)**

- **FR-036**: The FastAPI backend MUST provide a WebSocket endpoint at
  `WS /ws/assignments/{id}/progress` that pushes stage transition events in real time.
- **FR-037**: Each WebSocket event MUST include: `assignment_id`, `stage_name`, `status`
  (waiting / running / complete / failed), `timestamp`, and optional `escalation_id` when
  an escalation is triggered.

**UI Requirements (FR-038 – FR-041)**

- **FR-038**: The dashboard MUST be built with Next.js 15, React 19, TypeScript, Tailwind
  CSS, shadcn/ui, TanStack Query (server state), and Zustand (client state).
- **FR-039**: Dark mode MUST be the default and only design mode for v1.
- **FR-040**: The dashboard MUST be fully responsive across mobile, tablet, and desktop.
- **FR-041**: The Employee Detail page MUST include the New Assignment form with all fields
  specified in User Story 10 with client-side validation before any API call.

**n8n Deprecation (FR-042 – FR-044)**

- **FR-042**: n8n MUST be removed from the active runtime. The FastAPI orchestrator replaces
  n8n's role of sequencing the 10 discovery stages. `N8N_HOST` and `N8N_API_KEY` become
  optional environment variables.
- **FR-043**: Existing n8n workflow JSON files in src/workflows/ MUST be preserved as
  documentation and future integration reference. They MUST NOT be required at runtime.
- **FR-044**: The weekly summary workflow previously triggered by n8n cron MUST be replaced
  by a FastAPI background scheduler (APScheduler or equivalent).

---

### New Key Entities (Dashboard Layer)

- **DigitalEmployee** (registry): `id` (e.g., "bds-001"), `name`, `mission`, `status`
  (active / inactive), `current_assignment_id`, `current_stage`, `confidence_last_run`,
  `reports_generated_count`, `responsibilities[]`. Stored in PostgreSQL. One row per
  registered employee. Adding a new employee requires only a new row and its blueprint.
- **AssignmentProgressEvent**: Real-time event pushed over WebSocket. Fields:
  `assignment_id`, `stage_name`, `status`, `timestamp`, `escalation_id` (nullable),
  `company_name` (nullable).
- **User** (operator account): `id`, `email`, `hashed_password`, `role`, `created_at`.
- **Session**: `token_jti`, `user_id`, `expires_at`, `invalidated_at` (nullable).

---

### Updated Assumptions (Dashboard Additions)

- The dashboard communicates exclusively with the FastAPI backend. Direct calls to Claude,
  Tavily, or PostgreSQL from any Next.js page are explicitly out of scope and prohibited.
- Authentication for v1 uses simple email/password with JWT. OAuth and SSO are out of scope.
- Dark mode is the default and only theme for v1. A light mode toggle is out of scope.
- The Memory Explorer is for internal/debugging use only. It requires standard dashboard
  authentication but no additional role-based access control for v1.
- n8n workflow JSON files remain in the repository as reference material. They are not loaded,
  executed, or required at runtime in v1.
- Adding a new Digital Employee in a future version requires: a new employee blueprint,
  a runtime configuration block, skills/prompts, and a single row in the `digital_employees`
  registry table. The dashboard automatically discovers and displays all registered employees.
