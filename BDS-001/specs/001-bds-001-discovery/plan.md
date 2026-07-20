# Implementation Plan: BDS-001 Business Discovery Specialist + TechNova OS v1 Dashboard

**Branch**: `001-bds-001-discovery` | **Date**: 2026-07-19 (v2 update) | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/001-bds-001-discovery/spec.md` (v2 — Dashboard Layer added)

## Summary

BDS-001 is an AI-powered Digital Employee that transforms publicly available business
information into structured Business Discovery Reports for TechNova's Sales Team. The
system operates as a 10-stage research workflow with Claude AI as the reasoning engine for
business analysis, bottleneck identification, opportunity evaluation, and report generation.
A layered memory architecture persists discoveries across sessions to enable continuous
improvement. Human escalation is built into every stage as a first-class workflow path.

**v2 update**: The system is extended into **TechNova OS v1** — a full-stack web application
composed of three independent layers:

1. **Digital Employee Runtime** (existing, unchanged) — the BDS-001 Python modules.
2. **FastAPI Backend** (new) — REST API + WebSocket gateway that orchestrates the runtime
   and exposes structured endpoints. Replaces n8n's orchestration role.
3. **Next.js Dashboard** (new) — professional SaaS UI for operating Digital Employees.

n8n is removed from the active runtime. The existing n8n workflow JSON files are preserved
as documentation and future integration reference.

## Technical Context

### Digital Employee Runtime (existing)

| Attribute | Value |
|---|---|
| Language | Python 3.12 |
| Reasoning | Claude API (claude-sonnet-4-6 / OpenRouter) |
| Web Research | Tavily Search API |
| Storage | PostgreSQL 15 (long-term + semantic memory), n8n Data Store (episodic, preserved) |
| Testing | pytest 8.x + scenario-based validation |
| Performance | ≥95% research accuracy; report in under 30 minutes per company |
| Constraints | Public sources only; English only (v1.0); no confidential/paid data |

### FastAPI Backend (new)

| Attribute | Value |
|---|---|
| Framework | FastAPI + Uvicorn |
| Auth | JWT (python-jose) + bcrypt password hashing |
| WebSocket | FastAPI native WebSocket + asyncio event bus |
| Background tasks | asyncio + APScheduler (weekly summary cron) |
| Orchestration | Python async orchestrator replaces n8n workflow runner |
| Migrations | New SQL migrations 007_users.sql + 008_employee_registry.sql |

### Next.js Dashboard (new)

| Attribute | Value |
|---|---|
| Framework | Next.js 15 (App Router) |
| UI library | React 19, TypeScript, Tailwind CSS, shadcn/ui |
| Server state | TanStack Query v5 |
| Client state | Zustand |
| Theme | Dark mode (default and only) |
| Build | Production: `next build && next start`; Dev: `next dev` |

### n8n Status

n8n is **removed from active runtime**. `N8N_HOST` and `N8N_API_KEY` become optional
environment variables. Existing n8n workflow JSON files (`src/workflows/*.json`) are kept
in the repository as documentation only.

**Target Platform**: Linux server, Docker Compose (all services: PostgreSQL, FastAPI, Next.js)
**Scale/Scope**: 10+ qualified companies per day; episodic memory for 1,000+ past discoveries; weekly summary generation

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Check | Status |
|-----------|-------|--------|
| I. Business First | Every system component (orchestration, reasoning, memory, output) traces to a documented FR from spec.md. No technology component exists without a business justification. | ✅ PASS |
| II. Evidence Driven | Source citation is a first-class field in BusinessProfile and Bottleneck schemas. No recommendation object can be persisted without a confidence score and evidence list. | ✅ PASS |
| III. Accuracy Over Speed | Performance goal sets accuracy ≥95% as the primary constraint. Volume targets are secondary. Incomplete discovery records cannot enter the "complete" state. | ✅ PASS |
| IV. Critical Thinking | Multi-source verification is a discrete Stage 2 step in the reasoning workflow. Single-source findings are flagged as low-confidence by default. | ✅ PASS |
| V. Outcome Focused | All workflow outputs (Business Profile, Bottleneck, Opportunity, Report) map directly to success criteria SC-001 through SC-008. | ✅ PASS |
| VI. Continuous Improvement | Memory architecture includes episodic store (past discoveries), feedback ingestion (closed-won/lost), and weekly summary generation as first-class workflow paths. | ✅ PASS |

**Gate result: PASS — No violations. Complexity Tracking section omitted.**

## Project Structure

### Documentation (this feature)

```text
specs/001-bds-001-discovery/
├── plan.md              ← This file (v2)
├── research.md          ← Phase 0 output (resolved unknowns)
├── data-model.md        ← Phase 1 output (entity definitions)
├── quickstart.md        ← Phase 1 output (runtime setup guide)
├── checklists/
│   └── requirements.md  ← Spec quality checklist (all passed)
├── contracts/
│   ├── assignment-input.json
│   ├── business-discovery-report-output.json
│   ├── escalation-notification.json
│   └── weekly-summary-output.json
└── tasks.md             ← Phase 2 output (v2: Phases 10–12 added)
```

### Source Code (repository root)

```text
src/                            # Digital Employee Runtime (existing — UNCHANGED)
├── prompts/                    # Claude system prompts per workflow stage
│   ├── system-base.md
│   ├── stage-01-receive.md ... stage-09-roi.md
│   └── weekly-summary.md
├── workflows/                  # Stage implementation modules + n8n JSON (reference only)
│   ├── stage_01_receive.py     # ← Runtime modules; called by FastAPI orchestrator
│   ├── stage_02_discover.py
│   ├── ...
│   ├── stage_10_report.py
│   ├── main-discovery.json     # n8n reference (not loaded at runtime)
│   ├── weekly-summary.json     # n8n reference (not loaded at runtime)
│   └── escalation.json         # n8n reference (not loaded at runtime)
├── schemas/                    # JSON Schema definitions
├── memory/                     # Memory layers (working, episodic, longterm, semantic)
│   └── repositories/           # Database repository classes
├── tools/                      # Research tool wrappers (Tavily, Claude, duplicate detector)
├── scoring/                    # Confidence + priority scoring
├── reports/                    # Report builder, markdown renderer, weekly builder
├── config.py                   # Configuration loader
└── utils/                      # Logging utilities

api/                            # FastAPI Backend (NEW)
├── __init__.py
├── main.py                     # FastAPI app instance, CORS, router registration, startup
├── deps.py                     # Dependency injection: get_db, get_current_user
├── auth/
│   ├── router.py               # POST /auth/login, POST /auth/logout, GET /auth/me
│   ├── models.py               # User, Session SQLAlchemy models
│   └── service.py              # JWT creation/validation, bcrypt password hashing
├── routers/
│   ├── employees.py            # GET /api/employees, GET /api/employees/{id}
│   ├── assignments.py          # GET/POST /api/assignments, GET /api/assignments/{id}
│   ├── companies.py            # GET /api/companies, GET /api/companies/{id}
│   ├── reports.py              # GET /api/reports, GET /api/reports/{id}, /download
│   ├── memory.py               # GET /api/memory/{layer}
│   ├── analytics.py            # GET /api/analytics/kpis
│   └── escalations.py          # GET /api/escalations, PATCH /api/escalations/{id}/resolve
├── websocket/
│   └── progress.py             # WS /ws/assignments/{id}/progress
├── runtime/
│   └── orchestrator.py         # Background task: sequences stages 1–10 via asyncio
│                               # Replaces n8n's HTTP-call-node orchestration
├── scheduler/
│   └── weekly.py               # APScheduler cron: weekly summary (replaces n8n cron node)
└── models/
    ├── employee.py             # DigitalEmployee Pydantic models
    ├── assignment.py           # Assignment API models
    └── shared.py               # Response envelope {data, error, meta}

dashboard/                      # Next.js 15 Dashboard (NEW)
├── package.json
├── tsconfig.json
├── tailwind.config.ts
├── next.config.ts
└── src/
    ├── app/
    │   ├── layout.tsx           # Root layout: QueryClient provider, dark mode
    │   ├── (auth)/
    │   │   └── login/page.tsx   # Login form; stores JWT in httpOnly cookie
    │   └── (dashboard)/
    │       ├── layout.tsx       # Dashboard shell: Sidebar + Navbar + auth guard
    │       ├── page.tsx         # Overview: KPI cards + Recent Activity feed
    │       ├── employees/
    │       │   ├── page.tsx     # Employee list
    │       │   └── [id]/page.tsx # Employee detail + New Assignment form
    │       ├── assignments/
    │       │   └── [id]/progress/page.tsx  # 10-stage progress tracker (WebSocket)
    │       ├── companies/
    │       │   ├── page.tsx     # Company list with search/filter/sort
    │       │   └── [id]/page.tsx # Company detail + report viewer
    │       ├── reports/page.tsx # Reports list with preview/markdown/download
    │       ├── memory/page.tsx  # Memory Explorer (4 layer tabs)
    │       └── analytics/page.tsx # KPI analytics
    ├── components/
    │   ├── ui/                  # shadcn/ui primitives
    │   ├── layout/
    │   │   ├── Sidebar.tsx
    │   │   └── Navbar.tsx
    │   ├── employees/
    │   │   ├── EmployeeCard.tsx
    │   │   └── AssignmentForm.tsx  # New Assignment form with validation
    │   ├── assignments/
    │   │   └── StageProgress.tsx   # 10-stage pipeline with status badges
    │   ├── companies/
    │   │   ├── CompanyTable.tsx
    │   │   └── CompanyFilters.tsx
    │   └── shared/
    │       ├── KPICard.tsx
    │       └── ActivityFeed.tsx
    ├── lib/
    │   ├── api.ts               # Typed fetch wrapper (auth headers, error handling)
    │   └── websocket.ts         # WebSocket client (auto-reconnect)
    ├── hooks/
    │   └── useAssignmentProgress.ts  # Subscribes to WS; updates Zustand store
    ├── stores/
    │   ├── authStore.ts         # Zustand: user, isAuthenticated, login, logout
    │   └── progressStore.ts     # Zustand: per-assignment stage state
    └── types/
        └── index.ts             # TypeScript types: Employee, Assignment, Company, KPIs

migrations/                     # Database migrations (existing + new)
├── 001_core_tables.sql ... 006_knowledge_tables.sql  ← existing
├── 007_users.sql               # NEW: users + sessions tables
└── 008_employee_registry.sql   # NEW: digital_employees registry table

tests/
├── scenarios/                  # Existing runtime scenario tests
├── integration/                # Existing stage integration tests
├── unit/                       # Existing unit tests
└── api/                        # NEW: FastAPI endpoint integration tests
```

**Structure Decision (v2)**: Full-stack multi-layer project. The Digital Employee runtime
(`src/`) remains isolated and is never imported by the Next.js layer. The FastAPI backend
(`api/`) is the only entry point the dashboard interacts with. Adding a future Digital
Employee requires: a new `src/` module tree, a new row in `digital_employees`, and no
changes to the dashboard or the API router structure.

## Architecture Overview

### Full-Stack Component Roles (v2)

| Layer | Component | Technology | Role |
|---|---|---|---|
| Presentation | Dashboard UI | Next.js 15, React 19, shadcn/ui | Operator interface; never calls Claude, Tavily, or DB |
| API | REST endpoints | FastAPI + Uvicorn | Request routing, JWT auth, response envelope |
| API | WebSocket | FastAPI WebSocket | Real-time stage progress push to browser |
| Orchestration | Async Orchestrator | Python asyncio | Sequences stages 1–10; replaces n8n |
| Orchestration | Weekly Scheduler | APScheduler | Weekly summary cron; replaces n8n cron |
| Runtime | Reasoning Engine | Claude AI (claude-sonnet-4-6) | Business analysis, bottleneck ID, report generation |
| Runtime | Web Research | Tavily Search API | Company discovery, public information retrieval |
| Runtime | Working Memory | Python in-memory dict | Current session context (cleared per report) |
| Persistence | Episodic Memory | n8n Data Store (preserved) | Past discovery records, duplicate detection |
| Persistence | Long-Term Memory | PostgreSQL 15 | Digital Employee Library, ICP definitions |
| Persistence | Semantic Memory | PostgreSQL 15 | Business terminology, operational best practices |
| Persistence | Scoring | Python scoring module | 5-factor evidence-based confidence score |

### System Request Flow (v2)

```
[Operator Browser]
      │  HTTPS
      ▼
[Next.js 15 Dashboard]
      │  REST  POST /api/assignments
      ▼
[FastAPI Backend]
      │  Validates JWT → Creates ResearchAssignment → Spawns asyncio background task
      │
      ▼
[FastAPI Orchestrator  (asyncio background task)]
      │
      │  Calls existing Python stage modules in sequence:
      │    Stage 1:  stage_01_receive.py       → Research Plan
      │    Stage 2:  stage_02_discover.py      → CandidateCompany[]  (Tavily)
      │    Stage 3:  stage_03_qualify.py       → QualifiedCompany[]  (ICP + dedup)
      │    Stage 4:  stage_04_research.py      → BusinessProfile[]   (Claude)
      │    Stage 5:  stage_05_decision_makers.py → DecisionMakerProfile[]
      │    Stage 6:  stage_06_analysis.py      → Business Workflow Analysis
      │    Stage 7:  stage_07_bottlenecks.py   → Bottleneck[]
      │    Stage 8:  stage_08_opportunities.py → DigitalEmployeeOpportunity[]
      │    Stage 9:  stage_09_roi.py           → ROIEstimate[]
      │    Stage 10: stage_10_report.py        → BusinessDiscoveryReport (.md)
      │
      │  After each transition → emits AssignmentProgressEvent to asyncio event bus
      ▼
[FastAPI WebSocket  WS /ws/assignments/{id}/progress]
      │  Pushes event to browser within 2 seconds
      ▼
[Dashboard StageProgress component  — updates in real time, no page reload]

[Escalation path — any stage]
      └→ escalation_manager.py → EscalationRecord stored
         → AssignmentProgressEvent (escalation_id set) pushed to WebSocket
         → Alert banner in dashboard
         → Orchestrator pauses awaiting PATCH /api/escalations/{id}/resolve
```

### Memory Architecture (unchanged from v1 runtime)

```
┌─────────────────────────────────────────────────────────┐
│ Working Memory (per session)                            │
│  current_company, industry, research_notes, facts       │
│  Cleared after each report is delivered                 │
├─────────────────────────────────────────────────────────┤
│ Episodic Memory (n8n Data Store — preserved)            │
│  past_discovery_records, recommendation_history         │
│  Used for: duplicate detection, prior-research check    │
├─────────────────────────────────────────────────────────┤
│ Long-Term Memory (PostgreSQL)                           │
│  digital_employee_library, icp_definitions              │
│  industry_patterns, bottleneck_taxonomy                 │
│  Updated via: weekly reviews, sales feedback            │
├─────────────────────────────────────────────────────────┤
│ Semantic Memory (PostgreSQL)                            │
│  business_terminology, industry_knowledge               │
│  operational_best_practices, company_type_patterns      │
└─────────────────────────────────────────────────────────┘
```

### Confidence Scoring Design (unchanged)

Every recommendation object carries a `confidence_score` (0.0–1.0) computed from:
- **Source count**: How many independent public sources support the finding
- **Source recency**: Age of the most recent source (newer = higher)
- **Source credibility**: Type of source (official company site > news > social)
- **Internal consistency**: Whether sources agree with each other
- **Evidence completeness**: Percentage of required evidence fields populated

Threshold for escalation: configured by operator at deployment (default: 0.6).
Scores below threshold trigger escalation; the recommendation is not produced.

## Phase 0: Research Summary (original)

See `research.md` for full decision rationale. Key resolved decisions (v1 runtime):

| Unknown | Decision |
|---------|----------|
| Web research method | Tavily Search API (structured, citation-enabled) + direct site fetch |
| Confidence scoring | 5-factor weighted score (0.0–1.0); threshold configurable |
| Memory persistence | n8n Data Store (episodic) + PostgreSQL (long-term/semantic) |
| Human escalation channel | n8n notification node → replaced by FastAPI WebSocket + Dashboard alert |
| Duplicate detection | Exact domain match + fuzzy company name matching (≥85% similarity) |
| Report output format | Structured JSON persisted; Markdown rendered for human consumption |
| Digital Employee Library | JSON catalogue in PostgreSQL; TechNova maintains and provides |

### Phase 0 v2 addendum — TechNova OS v1 Architecture Decisions

| Unknown | Decision |
|---------|----------|
| Orchestration without n8n | Python asyncio background task in FastAPI; stages called as functions |
| Auth mechanism | JWT (python-jose) in httpOnly cookies; bcrypt passwords; server-side revocation |
| Real-time progress | FastAPI native WebSocket + asyncio event bus per assignment |
| Weekly summary trigger | APScheduler cron inside FastAPI startup; replaces n8n cron node |
| Dashboard–API boundary | Next.js calls only FastAPI REST/WS; no direct DB/Claude/Tavily calls |
| Future employee extensibility | `digital_employees` registry table; dashboard auto-discovers all rows |
| n8n status | Assets preserved in src/workflows/*.json; not loaded at runtime |

## Phase 1: Design Outputs (original runtime)

- `research.md` — resolved all technical unknowns
- `data-model.md` — entity schemas for all 10 key entities
- `contracts/` — 4 JSON Schema contracts covering I/O boundaries
- `quickstart.md` — deployment setup guide

---

## Phase 2: TechNova OS v1 Architecture (v2 update)

### Scope

Phase 2 adds three new implementation phases (10, 11, 12) to `tasks.md`. The existing
Phases 1–9 remain complete and are NOT re-implemented. Phase 2 work begins after reviewing
and accepting this updated plan.

### New Database Entities

Two new SQL migrations are required:

**007_users.sql**

```sql
CREATE TABLE users (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email       TEXT UNIQUE NOT NULL,
  hashed_pw   TEXT NOT NULL,
  role        TEXT NOT NULL DEFAULT 'operator',
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE sessions (
  jti           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id       UUID NOT NULL REFERENCES users(id),
  expires_at    TIMESTAMPTZ NOT NULL,
  invalidated_at TIMESTAMPTZ
);
```

**008_employee_registry.sql**

```sql
CREATE TABLE digital_employees (
  id                     TEXT PRIMARY KEY,  -- e.g. 'bds-001'
  name                   TEXT NOT NULL,
  mission                TEXT NOT NULL,
  status                 TEXT NOT NULL DEFAULT 'active',  -- active | inactive
  current_assignment_id  UUID REFERENCES research_assignments(id),
  current_stage          TEXT,
  confidence_last_run    FLOAT,
  reports_generated      INTEGER NOT NULL DEFAULT 0,
  responsibilities       TEXT[]  NOT NULL DEFAULT '{}'
);
```

### API Contract Additions

New contracts to be documented in `specs/001-bds-001-discovery/contracts/`:

- `api-employee-response.json` — single employee with memory summary
- `api-assignment-create-request.json` — new assignment form payload
- `api-kpi-response.json` — analytics KPIs envelope
- `api-progress-event.json` — WebSocket stage progress event schema

### FastAPI Orchestrator Design

The orchestrator (`api/runtime/orchestrator.py`) is a Python async background task:

```python
async def run_discovery(assignment_id: UUID, event_bus: asyncio.Queue):
    for stage_name, stage_fn in STAGE_MAP.items():
        await event_bus.put(ProgressEvent(stage=stage_name, status="running"))
        try:
            await stage_fn(assignment_id)
            await event_bus.put(ProgressEvent(stage=stage_name, status="complete"))
        except EscalationRequired as e:
            await event_bus.put(ProgressEvent(stage=stage_name, status="escalated",
                                              escalation_id=e.record_id))
            await wait_for_resolution(e.record_id)
        except Exception as e:
            await event_bus.put(ProgressEvent(stage=stage_name, status="failed"))
            raise
```

`STAGE_MAP` maps stage names to the existing `stage_0X_*.py` module functions. Each stage
module is imported directly — no HTTP calls between orchestrator and runtime.

### n8n Removal Impact

The following changes are needed in `src/config.py`:
- `N8N_HOST`: change from `_require()` to `_optional()`
- `N8N_API_KEY`: already `_optional()` — no change

The `n8n_client.py` tool continues to serve the episodic memory layer (n8n Data Store)
which is preserved. Only the workflow orchestration role of n8n is removed.

### Acceptance Criteria for Phase 2

- Operator can log in and access all dashboard pages without error.
- Creating an assignment from the dashboard triggers BDS-001 and WebSocket updates appear.
- All API endpoints return properly enveloped responses with correct HTTP status codes.
- The Next.js dashboard makes zero direct calls to Claude, Tavily, or PostgreSQL.
- All existing runtime tests (pytest tests/scenarios/) continue to pass unchanged.
- n8n is not listed as a required service in the updated docker-compose.yml.
