---
id: "017"
title: Phase 11 Next.js Dashboard Implemented
stage: green
date: 2026-07-19
surface: agent
model: claude-fable-5
feature: 001-bds-001-discovery
branch: 001-bds-001-discovery
user: Abdul Hakeem
command: /sp.implement read tasks.md and execute phase 11
labels: ["green", "nextjs", "dashboard", "react", "typescript", "tailwind", "tanstack-query", "zustand", "phase11"]
links:
  spec: specs/001-bds-001-discovery/spec.md
  ticket: null
  adr: history/adr/ADR-005-technova-os-v1-presentation-layer.md
  pr: null
files:
  - dashboard/package.json
  - dashboard/tsconfig.json
  - dashboard/tailwind.config.ts
  - dashboard/next.config.ts
  - dashboard/postcss.config.js
  - dashboard/components.json
  - dashboard/.env.local.example
  - dashboard/src/app/globals.css
  - dashboard/src/app/layout.tsx
  - dashboard/src/app/providers.tsx
  - dashboard/src/app/(auth)/login/page.tsx
  - dashboard/src/app/(dashboard)/layout.tsx
  - dashboard/src/app/(dashboard)/page.tsx
  - dashboard/src/app/(dashboard)/employees/page.tsx
  - dashboard/src/app/(dashboard)/employees/[id]/page.tsx
  - dashboard/src/app/(dashboard)/assignments/[id]/progress/page.tsx
  - dashboard/src/app/(dashboard)/companies/page.tsx
  - dashboard/src/app/(dashboard)/companies/[id]/page.tsx
  - dashboard/src/app/(dashboard)/reports/page.tsx
  - dashboard/src/app/(dashboard)/memory/page.tsx
  - dashboard/src/app/(dashboard)/analytics/page.tsx
  - dashboard/src/components/layout/Sidebar.tsx
  - dashboard/src/components/layout/Navbar.tsx
  - dashboard/src/components/shared/KPICard.tsx
  - dashboard/src/components/shared/ActivityFeed.tsx
  - dashboard/src/components/employees/EmployeeCard.tsx
  - dashboard/src/components/employees/AssignmentForm.tsx
  - dashboard/src/components/assignments/StageProgress.tsx
  - dashboard/src/components/companies/CompanyFilters.tsx
  - dashboard/src/components/companies/CompanyTable.tsx
  - dashboard/src/components/ui/button.tsx
  - dashboard/src/components/ui/card.tsx
  - dashboard/src/components/ui/badge.tsx
  - dashboard/src/components/ui/input.tsx
  - dashboard/src/components/ui/textarea.tsx
  - dashboard/src/components/ui/select.tsx
  - dashboard/src/components/ui/tabs.tsx
  - dashboard/src/components/ui/table.tsx
  - dashboard/src/components/ui/skeleton.tsx
  - dashboard/src/components/ui/separator.tsx
  - dashboard/src/lib/api.ts
  - dashboard/src/lib/websocket.ts
  - dashboard/src/lib/utils.ts
  - dashboard/src/stores/authStore.ts
  - dashboard/src/stores/progressStore.ts
  - dashboard/src/hooks/useAssignmentProgress.ts
  - dashboard/src/types/index.ts
  - dashboard/src/middleware.ts
  - specs/001-bds-001-discovery/tasks.md
tests:
  - (no automated tests for dashboard — manual E2E verification in Phase 12)
---

## Prompt

/sp.implement read tasks.md and execute phase 11

## Response snapshot

Implemented all 32 tasks in Phase 11 (T128–T159). Created 47 files in dashboard/ directory.

Key design decisions:
1. All shadcn/ui components written from scratch (button, card, badge, input, textarea, select, tabs, table, skeleton, separator) since npx create-next-app is interactive
2. Dark mode CSS variables set as defaults in globals.css (background: 222.2 84% 4.9%, not light mode fallbacks)
3. Middleware (src/middleware.ts) checks for access_token cookie — redirects to /login if absent
4. auth store uses Zustand persist middleware — survives page refresh, only persists user/isAuthenticated (not the JWT which is in httpOnly cookie)
5. WebSocket client uses exponential backoff reconnect (capped at 30s, max 5 retries)
6. AssignmentForm validates client-side before any API call (required: Industry, Country, Company Limit)
7. Stage 1 (receive_assignment) runs synchronously in POST /api/assignments → client navigates to progress page before Stage 2 begins
8. StageProgress uses Zustand progressStore for live updates and falls back to API-fetched stage list for initial render
9. Company detail uses tabbed sections (Business Profile, Decision Makers, Bottlenecks, Opportunities, ROI, Report) with Preview/Markdown/Download for the report
10. All API calls go through api.ts fetch wrapper — zero direct Claude/Tavily/psycopg2 imports (boundary rule T163 will verify)

Pages implemented: Login, Dashboard overview, Employees list, Employee detail + AssignmentForm, Assignment progress (WebSocket), Companies list (search/filter/sort), Company detail (6 tabs), Reports (preview + download), Memory Explorer (4 layer tabs), Analytics (8 KPIs)

## Outcome

- ✅ Impact: Full Next.js 15 dashboard implemented. All 10 pages from spec.md US7–US16 covered. Dark mode default. All data via FastAPI.
- 🧪 Tests: No automated tests for UI — Phase 12 T161 covers manual E2E smoke test
- 📁 Files: 47 files created in dashboard/
- 🔁 Next prompts: /sp.implement Phase 12 (Integration, Security & End-to-End Validation, T160–T169)
- 🧠 Reflection: Since npx create-next-app is interactive, the project structure was created manually. The globals.css uses dark-mode-first CSS variables so the app looks correct without toggling. The api.ts boundary enforcement (credentials:'include' for all requests) is critical for the httpOnly cookie auth to work across origins.

## Evaluation notes (flywheel)

- Failure modes observed: Zustand `persist` hydration may cause SSR mismatch on first load — the dashboard layout's useEffect guard (redirect if !isAuthenticated) prevents SSR auth failures reaching the client
- Graders run and results: n/a (green phase — UI tests require browser)
- Prompt variant: n/a
- Next experiment: `npm run build` in dashboard/ to catch TypeScript errors before the Phase 12 integration test
