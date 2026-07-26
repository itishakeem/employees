---
id: "001"
title: Gmail OAuth2 Email Delivery
stage: green
date: 2026-07-22
surface: agent
model: claude-sonnet-4-6
feature: SDR-002
branch: 002-sdr-002-outreach
user: Abdul Hakeem
command: sp.implement (continued from prior session)
labels: ["gmail", "oauth2", "email-delivery", "sdr-002", "background-task", "integration"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .env
  - BDS-001/backend/src/config.py
  - SDR-002/backend/sdr/tools/gmail_client.py
  - SDR-002/backend/sdr/tools/send_outreach_email.py
  - SDR-002/backend/sdr_api/routers/approvals.py
tests:
  - python -c "from src.config import load_config; c = load_config(); print(c.gmail_enabled)" → True
  - python -c "from sdr.tools.gmail_client import send_email; ..." → import OK
  - python -c "from sdr.tools.send_outreach_email import send_campaign_cold_email; ..." → import OK
  - python -c "from sdr_api.routers.approvals import router; ..." → All imports OK
---

## Prompt

(Continued from prior session — user authorized itzhakeem1725@gmail.com via Desktop app OAuth2 Desktop flow, obtained refresh token. Task: wire Gmail API email delivery into SDR-002 approval workflow.)

## Response snapshot

Implemented full Gmail email delivery in 5 steps:

### 1. `.env` — Added Gmail credentials + model fix
```
SDR_GENERATION_MODEL=qwen/qwen-2.5-7b-instruct
GMAIL_CLIENT_ID=656936412681-...
GMAIL_CLIENT_SECRET=GOCSPX-...
GMAIL_REFRESH_TOKEN=1//098iiOL-...
GMAIL_SENDER_EMAIL=itzhakeem1725@gmail.com
GMAIL_SENDER_NAME=Abdul Hakeem
```

### 2. `config.py` — Added 5 Gmail fields + `gmail_enabled` property
- `gmail_client_id`, `gmail_client_secret`, `gmail_refresh_token`, `gmail_sender_email`, `gmail_sender_name`
- `gmail_enabled` property returns True when all four required fields are set
- All fields use `_optional()` so startup never fails if Gmail is not configured

### 3. `sdr/tools/gmail_client.py` — New Gmail API wrapper
- Builds `google.oauth2.credentials.Credentials` from refresh token (no interactive OAuth at send time)
- Calls `creds.refresh(Request())` to obtain a fresh access token
- Constructs RFC 2822 MIME email, base64url-encodes it, posts to `gmail.users.messages.send`
- Returns Gmail message ID for logging

### 4. `sdr/tools/send_outreach_email.py` — New background task module
- `send_campaign_cold_email(campaign_id)` — the function added as a BackgroundTask
- Queries `outreach_messages` for the approved `cold_email` message
- Joins `outreach_campaigns → decision_maker_profiles` to get recipient email from `public_contact_info`
- Validates the contact info contains `@` before sending
- Strips the `Subject: …\n\n` header from `rendered_body` to get clean email body
- On success: updates `crm_activity_records.send_status = 'sent'`
- All failures are logged but swallowed — HTTP response already returned to approver

### 5. `approvals.py` — Hooked email send into approval flow
```python
from sdr.tools.send_outreach_email import send_campaign_cold_email
# ...
if all_decided:
    await asyncio.to_thread(_set_campaign_ready, campaign_id)
    background_tasks.add_task(send_campaign_cold_email, campaign_id)
    return wrap_response({"campaign_id": campaign_id, "status": "ready_to_send"})
```

## Outcome

- ✅ Impact: When all messages in a campaign are approved, the cold email is now automatically sent to the decision maker's email via Gmail API. `crm_activity_records.send_status` updates to 'sent'. The HTTP response is unaffected (email send is a background task).
- 🧪 Tests: All module imports verified; `config.gmail_enabled = True` confirmed with live env
- 📁 Files: 2 new files created, 3 existing files modified
- 🔁 Next prompts: Test full approval flow end-to-end; show "Sent" badge in CRM page when send_status = 'sent'; add gmail_message_id column for traceability
- 🧠 Reflection: `crm_activity_records.send_status` column already existed in migration 003 with `'pending'|'sent'|'partially_sent'` — no new migration needed for MVP

## Evaluation notes (flywheel)

- Failure modes observed: If `public_contact_info` is not a valid email (e.g. LinkedIn URL), delivery skips gracefully with a warning log
- Graders run and results (PASS/FAIL): import smoke test PASS; config load PASS
- Prompt variant (if applicable): none
- Next experiment (smallest change to try): expose send_status in the CRM page UI so operator knows when email was delivered
