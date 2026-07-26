---
id: 003
title: Fix create campaign network error debugging
stage: general
date: 2026-07-22
surface: agent
model: claude-sonnet-4-6
feature: SDR-002
branch: 002-sdr-002-outreach
user: Abdul Hakeem
command: debug session (continuation)
labels: ["debugging","sdr-002","cors","backend","servers","create-campaign"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - SDR-002/backend/sdr_api/routers/outreach.py
  - SDR-002/backend/sdr/stages/stage_01_validate.py
  - SDR-002/backend/sdr/stages/stage_02_extract.py
  - SDR-002/backend/sdr/prompts/email-cold.md
  - SDR-002/backend/sdr/stages/stage_04_email.py
  - BDS-001/frontend/src/app/(dashboard)/outreach/page.tsx
tests:
  - curl POST /api/outreach with valid token → 202 (confirmed working)
  - CORS preflight OPTIONS /api/outreach → 200 with access-control-allow-credentials: true
  - CORS actual POST response → access-control-allow-credentials: true
---

## Prompt

create campaign error: Cannot reach the server. Make sure the backend is running on port 8000.

## Response snapshot

Diagnosed and fixed the "Cannot reach the server" error on campaign creation:

**Root cause:** The servers had crashed/stopped between sessions. The "Failed to fetch" TypeError only appears when nothing is listening on port 8000.

**Investigation confirmed:**
- CORS preflight (OPTIONS /api/outreach): 200 with `access-control-allow-credentials: true` ✓
- CORS actual POST response: also includes `access-control-allow-credentials: true` ✓
- Direct curl POST with valid auth cookie: 202 with campaign_id ✓
- TestClient POST: 202 ✓

**Earlier fixes in this session (context carried from prior session):**
- `sdr_api/routers/outreach.py`: Fixed wrong WebSocket import (`api.runtime` → `sdr_api.runtime`); fixed uuid[] parsing for decision_maker_profile_ids
- `sdr/stages/stage_01_validate.py`: Added `_parse_pg_array()` helper; applied to all 4 uuid[] fields; removed incorrect `digital_presence_summary` structural check
- `sdr/stages/stage_02_extract.py`: Added `_build_workflow_summary()` fallback that synthesises from `products_services`, `customer_segments`, `revenue_model` when `digital_presence_summary` is None
- `sdr/prompts/email-cold.md`: Removed `meeting_booking_url` from input variables; changed CTA to reply-based (no booking links)
- `sdr/stages/stage_04_email.py`: Removed `Meeting Booking URL` from prompt user message
- `BDS-001/frontend/src/app/(dashboard)/outreach/page.tsx`: Removed meeting URL field from modal; improved error messages

**Servers restarted and verified:**
- Backend: http://localhost:8000 → health 200 ✓
- Frontend: http://localhost:3000 → port open ✓
- All test campaigns cleared (duplicate guard reset)

## Outcome

- ✅ Impact: Both servers running; campaign creation endpoint confirmed working via curl (202)
- 🧪 Tests: curl POST + TestClient confirmed 202 on valid requests; CORS headers verified
- 📁 Files: outreach.py, stage_01_validate.py, stage_02_extract.py (prior session fixes)
- 🔁 Next prompts: Test campaign creation from browser; verify pipeline stages 4-9 with valid AI model
- 🧠 Reflection: "Failed to fetch" TypeError == server not running, not a code bug. CORS was fine throughout.

## Evaluation notes (flywheel)

- Failure modes observed: Misleading "Cannot reach the server" message masked that the backend had crashed between sessions, not that there was a CORS or code bug
- Graders run and results (PASS/FAIL): curl test PASS, TestClient PASS
- Prompt variant (if applicable): null
- Next experiment: Add server health indicator to frontend header to make server status visible without opening DevTools
