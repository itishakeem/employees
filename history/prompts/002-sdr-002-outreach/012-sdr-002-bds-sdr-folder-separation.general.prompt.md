---
id: "012"
title: BDS SDR Folder Separation
stage: general
date: 2026-07-22
surface: agent
model: claude-sonnet-4-6
feature: SDR-002
branch: 001-bds-001-discovery
user: Abdul Hakeem
command: general
labels: ["refactor", "separation", "folder-structure", "sdr-002", "bds-001"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - SDR-002/backend/sdr/ (moved from BDS-001/backend/sdr/)
  - SDR-002/backend/sdr_api/routers/outreach.py
  - SDR-002/backend/sdr_api/routers/approvals.py
  - SDR-002/backend/sdr_api/runtime/sdr_orchestrator.py
  - SDR-002/backend/data/offer-library.json
  - SDR-002/backend/migrations/001-004_*.sql
  - SDR-002/backend/tests/sdr/
  - SDR-002/backend/conftest.py
  - SDR-002/backend/pyproject.toml
  - SDR-002/frontend/src/components/outreach/
  - SDR-002/specs/contracts/
  - SDR-002/history/prompts/
  - BDS-001/backend/api/main.py (updated imports)
  - BDS-001/frontend/next.config.ts (webpack @sdr-002 alias)
  - BDS-001/frontend/tsconfig.json (@sdr-002 path alias)
  - BDS-001/frontend/src/app/(dashboard)/outreach/page.tsx (updated imports)
  - BDS-001/frontend/src/app/(dashboard)/outreach/[id]/page.tsx (updated imports)
  - BDS-001/frontend/src/app/(dashboard)/outreach/[id]/sequence/page.tsx (updated imports)
tests:
  - SDR-002/backend/tests/sdr/scenarios/test_outreach_generation.py
  - SDR-002/backend/tests/sdr/scenarios/test_low_confidence_escalation.py
  - SDR-002/backend/tests/sdr/contract/test_contracts.py
---

## Prompt

keep separate folders and files for BDS and SDR

## Response snapshot

Restructured the repository so BDS-001 and SDR-002 live as separate first-class projects under TECHNOVA/employees/.

**What moved to SDR-002:**
- `sdr/` Python package (all stages, models, memory, scoring, validation, tools, prompts) → `SDR-002/backend/sdr/`
- API layer packaged as `sdr_api` to avoid namespace collision with BDS-001's `api` package → `SDR-002/backend/sdr_api/routers/` and `SDR-002/backend/sdr_api/runtime/`
- SDR migrations renumbered 001–004 → `SDR-002/backend/migrations/`
- `offer-library.json` → `SDR-002/backend/data/`
- All SDR scenario, contract, and unit tests → `SDR-002/backend/tests/sdr/`
- SDR UI components → `SDR-002/frontend/src/components/outreach/`
- JSON schema contracts → `SDR-002/specs/contracts/`
- Prompt History Records → `SDR-002/history/prompts/`

**What stayed in BDS-001:**
- Shared FastAPI platform: `api/main.py`, `api/auth/`, `api/deps.py`, `api/models/`, `api/websocket/`, `api/scheduler/`
- Shared platform library: `src/` (config, db, logging, tools)
- BDS-001 domain: `api/routers/` (assignments, companies, employees, reports, etc.), `api/runtime/orchestrator.py`
- BDS-001 migrations 001–010
- Shared Next.js app: all BDS-001 pages, layout, auth, shared UI components
- Next.js outreach pages (`app/(dashboard)/outreach/`) — must stay in Next.js project root

**Cross-project wiring:**
- `BDS-001/backend/api/main.py`: adds `SDR-002/backend` to `sys.path` then imports `from sdr_api.routers.outreach import router` and `from sdr_api.routers.approvals import router`
- `SDR-002/backend/conftest.py`: adds `BDS-001/backend` to `sys.path` so tests can import `api.*` and `src.*` shared code
- `BDS-001/frontend/next.config.ts`: webpack alias `@sdr-002 → SDR-002/frontend/src`
- `BDS-001/frontend/tsconfig.json`: TypeScript path `@sdr-002/*` for IDE resolution
- BDS-001 outreach pages import SDR-002 components via `@sdr-002/components/outreach/`

## Outcome

- ✅ BDS-001/ contains only BDS-001 domain code and the shared TechNova OS platform
- ✅ SDR-002/ contains all SDR domain code, API layer, data, migrations, tests, specs, and history
- ✅ No BDS-001 files were deleted or broken — shared platform serves both
- ✅ SDR-002 tests run standalone from SDR-002/backend/ using conftest.py path injection

## Evaluation notes (flywheel)

- Next.js app routes must live in BDS-001/frontend/src/app/ — they reference SDR-002 components via @sdr-002 alias
- Python package separation: `sdr` package in SDR-002/backend/sdr/, `sdr_api` wiring in SDR-002/backend/sdr_api/ — avoids namespace collision with BDS-001's `api` package
- SDR-002 conftest adds BDS-001/backend to sys.path so shared code is available to SDR-002 tests without duplication
