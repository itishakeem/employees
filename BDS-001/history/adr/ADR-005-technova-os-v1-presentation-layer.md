# ADR-005: TechNova OS v1 — Full-Stack Presentation Layer

- **Status:** Accepted
- **Date:** 2026-07-19
- **Feature:** BDS-001 — Business Discovery Specialist / TechNova OS v1
- **Context:** BDS-001 was a backend-only system. The Sales Manager interacted through
  n8n webhook inputs, received reports as Markdown files, and had no browser-based
  interface. TechNova OS v1 requires a professional SaaS-quality web dashboard for
  operators to create assignments, track BDS-001 in real time, browse discovered companies
  and reports, and inspect memory layers. The dashboard must be designed so that adding a
  second Digital Employee (SDR, Receptionist, etc.) requires no structural changes to the
  UI or API. The architecture team evaluated the frontend framework, API design, auth
  strategy, and the extensibility mechanism together, as these choices are tightly coupled
  and would change as a unit.

## Decision

TechNova OS v1 adopts the following full-stack presentation layer cluster:

**Frontend (dashboard/)**

- **Framework**: Next.js 15 (App Router) with React 19 and TypeScript
- **UI Component Library**: shadcn/ui (copy-paste components, Radix UI primitives)
- **Styling**: Tailwind CSS (utility-first, co-located with component files)
- **Server state**: TanStack Query v5 (caching, background refetch, pagination)
- **Client state**: Zustand (auth session, WebSocket stage progress per assignment)
- **Theme**: Dark mode as default and only theme for v1
- **WebSocket client**: Custom typed wrapper in `dashboard/src/lib/websocket.ts`
  with exponential backoff reconnect

**API Layer (api/)**

- **Framework**: FastAPI + Uvicorn (Python 3.12)
- **Protocol**: REST (JSON) for standard CRUD; WebSocket for real-time progress
- **Response envelope**: `{ "data": T, "error": string | null, "meta": dict }`
  on every endpoint
- **Auth**: JWT (python-jose) stored in httpOnly, Secure, SameSite=Lax cookies;
  bcrypt (passlib) for password hashing; server-side session revocation via
  `sessions.invalidated_at` in PostgreSQL

**Strict API boundary (enforced rule, not just convention)**

The Next.js dashboard MUST NEVER import or call the Anthropic SDK, Tavily SDK,
or psycopg2 directly. All business data flows through the FastAPI backend exclusively.
This boundary is verified in Phase 12 by a grep audit (T163 in tasks.md).

**Digital Employee extensibility mechanism**

A `digital_employees` PostgreSQL table (migration 008) stores one row per registered
Digital Employee. The dashboard's `/api/employees` endpoint lists all rows. Adding a
future employee (SDR-001, REC-001, etc.) requires only:

1. A new `src/` runtime module tree for that employee
2. A new row in `digital_employees`
3. No changes to any dashboard page, component, or API router

## Consequences

### Positive

- **Full TypeScript coverage**: Shared type definitions in `dashboard/src/types/index.ts`
  cover every API response shape. Type mismatches between frontend and FastAPI responses
  are caught at compile time, not in production.
- **shadcn/ui is dependency-light**: Components are inlined in the codebase, not pulled
  from a version-locked package. Design system updates do not require a package manager
  bump; engineers own every component.
- **TanStack Query handles real-world async complexity**: Automatic background refetching,
  stale-while-revalidate, optimistic updates, and pagination are available without
  hand-rolled fetch logic.
- **Strict boundary enables independent evolution**: The Digital Employee runtime (`src/`)
  can be refactored, versioned, or replaced without touching a single dashboard file.
- **Registry extensibility is zero-dashboard-change**: The `digital_employees` table as
  the discovery mechanism means the dashboard is future-proof for new employees by design,
  not by convention.
- **httpOnly JWT cookies eliminate the main XSS risk**: Tokens cannot be read by
  JavaScript running in the page, even if a third-party script injection occurs.
- **Next.js App Router enables parallel page loading**: Dashboard and employees data can
  load in parallel server-side; the 10 dashboard pages use `loading.tsx` skeletons for
  fast perceived performance.

### Negative

- **React 19 + Next.js 15 is cutting-edge at time of writing**: Some third-party
  libraries (analytics, charting) may not have full React 19 compatibility. Engineers
  should prefer shadcn/ui's built-in patterns over third-party UI libraries where possible.
- **Dual state management (TanStack Query + Zustand) requires discipline**: Without a
  clear rule, engineers may cache the same data in both systems. Rule: TanStack Query owns
  all server-derived state; Zustand owns purely client-side state (auth, WebSocket).
- **shadcn/ui updates are manual**: Running `npx shadcn add button` re-scaffolds a
  component. Engineers must manually merge upstream changes when the shadcn design system
  releases improvements. This is a trade-off against having full design system control.
- **App Router has a steeper learning curve**: Engineers unfamiliar with React Server
  Components and the `use client` directive boundary will need onboarding. Server-only
  data fetching in Page components requires discipline to avoid accidentally turning pages
  into client-only components.
- **httpOnly cookies require CORS configuration**: The Next.js dashboard must send
  `credentials: 'include'` on every fetch, and the FastAPI backend must set
  `allow_credentials=True` in CORS with an explicit `allow_origins` list. Misconfiguration
  causes silent auth failures in development.
- **Server-side session revocation requires a DB round trip per request**: Every
  authenticated API call checks `sessions.invalidated_at` in PostgreSQL. At v1 scale this
  is acceptable; at high request volume, a Redis token blacklist would be more performant
  (flagged as v2 optimization).

## Alternatives Considered

**Alternative A — SvelteKit + Tailwind + PicoCSS**
Use SvelteKit for the frontend with a minimal CSS framework.

Why rejected: SvelteKit has a smaller ecosystem of SaaS-quality, accessible component
libraries compared to React. The developer talent pool for SvelteKit is narrower, increasing
hiring risk. TanStack Query's SvelteKit integration, while available, is less mature than
the React version. PicoCSS is not suited for a data-dense, dark-mode SaaS dashboard with
sortable tables, slide-in panels, and real-time progress visualizations.

**Alternative B — React SPA (Vite) + Express API**
Build a pure client-side React app (no server-side rendering) with a separate Express.js
or Fastify API layer for the frontend.

Why rejected: Adding an Express server alongside FastAPI introduces a third backend service
with its own lifecycle, port, and configuration. File-based routing (Next.js App Router)
and integrated API routes eliminate this overhead. A pure SPA also loses server-side
rendering for the dashboard overview page, which matters for initial load performance when
the operator has many companies and reports.

**Alternative C — tRPC instead of REST**
Use tRPC for end-to-end type-safe API calls between Next.js and the API layer.

Why rejected: tRPC requires both client and server to be in TypeScript (or have TypeScript
bindings). The API backend is FastAPI (Python). There is no production-ready Python tRPC
server implementation. REST with shared TypeScript types defined in `dashboard/src/types/`
achieves the same type-safety goal without requiring the backend to be rewritten in Node.js.

**Alternative D — GraphQL (Apollo)**
Use a GraphQL API instead of REST for flexible data fetching across dashboard pages.

Why rejected: GraphQL's main advantage is supporting multiple clients with different data
needs from a single endpoint. TechNova OS v1 has exactly one client. The overhead of
defining schemas, resolvers, and a GraphQL server alongside FastAPI is not justified. REST
endpoints with well-defined response shapes (enforced by the envelope pattern and TypeScript
types) provide equivalent strictness with significantly less infrastructure.

**Alternative E — JWT in localStorage**
Store the JWT token in localStorage instead of httpOnly cookies for simplicity.

Why rejected: localStorage is accessible to all JavaScript running in the page, including
third-party scripts. A cross-site scripting (XSS) vulnerability anywhere in the dashboard
would expose the JWT and all operator data. httpOnly cookies are not accessible to JavaScript,
eliminating this risk class entirely. The additional complexity of CORS `credentials: 'include'`
is acceptable for this security benefit.

**Alternative F — Chakra UI or MUI instead of shadcn/ui**
Use a traditional React component library (Chakra UI v3 or Material UI v6).

Why rejected: Both Chakra and MUI are version-locked dependencies that constrain the design
system to the library's opinionated aesthetics and update cadence. shadcn/ui components are
inlined, meaning TechNova owns the design system entirely. For a SaaS product that will be
used internally, full design control is more valuable than the convenience of `npm update`.
Chakra's dark mode theming system is also less ergonomic with Tailwind CSS than shadcn's
Tailwind-native approach.

## References

- Feature Spec: `specs/001-bds-001-discovery/spec.md` — FR-030 through FR-041 (dashboard auth, REST API, WebSocket, UI requirements)
- Implementation Plan: `specs/001-bds-001-discovery/plan.md` — §Technical Context (Next.js, FastAPI), §Project Structure (dashboard/, api/), §Architecture Overview
- Tasks: `specs/001-bds-001-discovery/tasks.md` — T128–T159 (Phase 11), T162–T163 (Phase 12 security + boundary audit)
- Related ADRs: ADR-001 (Business First — all dashboard decisions trace to business requirements in spec.md), ADR-004 (Orchestration — FastAPI backend role that the dashboard calls)
- PHR: `history/prompts/001-bds-001-discovery/014-technova-os-v1-architecture-redesign.spec.prompt.md`
