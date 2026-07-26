---
id: "016"
title: Fix Companies Duplicate Key and Multi-Feature Fixes
stage: general
date: 2026-07-22
surface: agent
model: claude-sonnet-4-6
feature: none
branch: 002-sdr-002-outreach
user: Abdul Hakeem
command: (session continuation — bug fix)
labels: ["bug-fix","companies","duplicate-key","pdf-preview","sdr-002","gmail","employees","dashboard"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - BDS-001/backend/api/routers/companies.py
  - BDS-001/backend/api/routers/employees.py
  - BDS-001/backend/api/routers/analytics.py
  - BDS-001/frontend/src/app/(dashboard)/reports/page.tsx
  - BDS-001/frontend/src/components/employees/EmployeeCard.tsx
  - BDS-001/frontend/src/app/(dashboard)/page.tsx
  - BDS-001/backend/src/workflows/stage_10_report.py
  - SDR-002/backend/sdr/tools/gmail_client.py
  - SDR-002/backend/sdr/tools/send_outreach_email.py
  - SDR-002/backend/sdr_api/routers/approvals.py
tests:
  - null
---

## Prompt

(Session continuation) Debug duplicate key error in CompanyTable — `b8b64a38-8790-4fe3-aca7-0f7ec34a40b6` appearing twice. Fix all frontend/backend issues identified in session: PDF preview, download PDF, SDR model on OpenRouter free, employees section showing all employees, dashboard showing real updates.

## Response snapshot

Root cause of duplicate CompanyTable key: `list_companies` used a plain `LEFT JOIN business_discovery_reports bdr ON bdr.qualified_company_id = qc.id` — since multiple BDRs exist for the same company (Azizi Developments had 8 duplicate reports from server-restart re-runs), the JOIN produced one result row per report. Fixed by replacing the JOIN with a `LEFT JOIN LATERAL (SELECT ... ORDER BY created_at DESC LIMIT 1) bdr ON true` which guarantees at most one BDR row per qualified company.

Additional work completed this session:
- Gmail OAuth2 email delivery implemented (gmail_client.py + send_outreach_email.py)
- Stage 10 duplicate report guard (_existing_report_id pre-check)
- analytics.py fixed (escalation_records table, resolved_at IS NULL)
- SDR-002 seeded in digital_employees table
- EmployeeCard conditional rendering for SDR-002 (campaigns + channel)
- Dashboard refetchInterval reduced to 10s/15s for real-time feel
- Reports page: PDF inline preview (iframe blob URL) and PDF download
- SDR_GENERATION_MODEL changed to meta-llama/llama-3.1-8b-instruct:free

## Outcome

- ✅ Impact: Companies page no longer throws React duplicate key error; all companies render correctly without duplicates
- 🧪 Tests: Manual — backend health check passed; frontend rendering verified
- 📁 Files: companies.py (LATERAL subquery fix)
- 🔁 Next prompts: Test Gmail delivery end-to-end, verify SDR pipeline generates campaigns with free model
- 🧠 Reflection: The LEFT JOIN on a one-to-many relationship (one company → many reports) is a classic cause of fan-out duplicates; LATERAL with LIMIT 1 is the idiomatic PostgreSQL fix

## Evaluation notes (flywheel)

- Failure modes observed: Plain LEFT JOIN on reports table multiplied company rows; duplicate report guard prevents new duplicates but existing ones in DB still caused the join fan-out
- Graders run and results (PASS/FAIL): n/a
- Prompt variant (if applicable): n/a
- Next experiment: Add DB-level UNIQUE constraint on (assignment_id, qualified_company_id) in business_discovery_reports to prevent future duplicates at source
