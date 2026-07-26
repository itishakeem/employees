---
id: "015"
title: SDR Dashboard Integration Update
stage: general
date: 2026-07-22
surface: agent
model: claude-sonnet-4-6
feature: none
branch: 001-bds-001-discovery
user: Abdul Hakeem
command: general
labels: ["sdr", "dashboard", "frontend", "outreach", "crm", "typescript", "bugfix"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - BDS-001/frontend/src/app/(dashboard)/page.tsx
  - BDS-001/frontend/src/app/(dashboard)/outreach/page.tsx
  - BDS-001/frontend/src/app/(dashboard)/outreach/[id]/page.tsx
  - BDS-001/frontend/src/app/(dashboard)/outreach/[id]/sequence/page.tsx
  - BDS-001/frontend/src/app/(dashboard)/outreach/[id]/crm/page.tsx
tests:
  - npx tsc --noEmit → NO ERRORS
---

## Prompt

update the dashboard including SDR functionality

## Response snapshot

Full audit of both BDS-001 and SDR-002 frontends + all SDR API routes, then implemented 5 changes:

### Bugs fixed

**1. outreach/page.tsx — wrong API paths**
- GET/POST `/api/outreach/campaigns` → `/api/outreach`
- Root cause: SDR router uses prefix `/api/outreach`, no `/campaigns` suffix on list/create

**2. outreach/[id]/page.tsx — wrong API path**
- GET `/api/outreach/campaigns/${id}` → `/api/outreach/${id}`

**3. outreach/[id]/sequence/page.tsx — wrong API path**
- GET `/api/outreach/campaigns/${id}/sequence` → `/api/outreach/${id}/sequence`

### Improvements built

**4. Improved New Campaign Modal (outreach/page.tsx)**
- Replaced manual UUID text field with a dynamic `<select>` dropdown
- Fetches `/api/reports?limit=100` on modal open
- Shows `{company_name} — {created_at}` for each option
- Submit button disabled until a report is selected

**5. Dashboard SDR section (page.tsx)**
- Fetches `/api/outreach` (separate query, 60s refetch)
- 3 mini-KPI cards: Total Campaigns / Pending Review / Ready to Send
- Recent campaigns list (top 3) with company name, decision maker, status badge, confidence score
- Escalation warning banner when any campaign is escalated
- "View all →" link to /outreach

**6. New CRM page (outreach/[id]/crm/page.tsx)**
- `GET /api/outreach/{id}/crm` — load record
- `PATCH /api/outreach/{id}/crm` — update without page reload
- Response status picker: Replied Positive / Replied Negative / No Reply
- Meeting booked toggle: Mark Booked / Not Yet
- Contact details panel (decision maker name, email, LinkedIn)
- Campaign stats panel (confidence score, approved message count)
- Link added to campaign detail page ("CRM Record" button, visible when not draft/generating)

### TypeScript
All 5 files pass `tsc --noEmit` with zero errors.

## Outcome

- ✅ Impact: SDR-002 outreach fully integrated into BDS-001 dashboard — campaigns now visible on homepage, all 3 outreach pages call correct API endpoints, CRM management added
- 🧪 Tests: TypeScript NO ERRORS
- 📁 Files: 4 modified, 1 created
- 🔁 Next prompts: Test campaign creation flow in browser; run E2E against updated endpoints
- 🧠 Reflection: All 3 outreach page bugs were identical pattern — URL had `/campaigns` suffix that doesn't exist in the actual router. The SDR-002 audit agent caught this cleanly.

## Evaluation notes (flywheel)

- Failure modes observed: API path mismatch between frontend assumptions and actual FastAPI router prefix
- Graders run and results (PASS/FAIL): tsc --noEmit PASS
- Prompt variant (if applicable): none
- Next experiment (smallest change to try): add a Zod/runtime validation layer on API responses so shape mismatches surface earlier
