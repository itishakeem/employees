---
id: 004
title: Fix OpenRouter free model for SDR pipeline
stage: general
date: 2026-07-22
surface: agent
model: claude-sonnet-4-6
feature: SDR-002
branch: 002-sdr-002-outreach
user: Abdul Hakeem
command: use openrouter free models then restart servers
labels: ["openrouter","free-model","sdr-002","pipeline","model-config"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .env
tests:
  - Full SDR pipeline test (TestClient) → status=pending_approval, 7 messages generated
  - Stages 1-8 all passed with nvidia/nemotron-3-super-120b-a12b:free
---

## Prompt

use openrouter free models then restart servers: Error code: 404 - {'error': {'message': 'This model is unavailable for free. The paid version is available now - use this slug instead: meta-llama/llama-3.1-8b-instruct', 'code': 404}, 'user_id': 'user_3FWSEmCa5CGiDRFQTZBm6QOkbDf'}

## Response snapshot

Queried OpenRouter `/api/v1/models` to find the 17 currently available free models. Tested candidates:
- `meta-llama/llama-3.1-8b-instruct:free` — "unavailable for free"
- `mistralai/mistral-7b-instruct:free` — "no endpoints found"
- `google/gemma-2-9b-it:free` — "no endpoints found"
- `google/gemma-4-31b-it:free` — provider error
- `nvidia/nemotron-3-super-120b-a12b:free` — ✅ responds

Updated `.env`:
- `OPENROUTER_MODEL=nvidia/nemotron-3-super-120b-a12b:free`
- `SDR_GENERATION_MODEL=nvidia/nemotron-3-super-120b-a12b:free`

Full pipeline test confirmed all 9 stages complete in ~5-6 minutes:
- Stage 4 (cold email) ✓
- Stage 5 (LinkedIn ×2) ✓
- Stage 6 (sequence) ✓
- Stage 7 (call notes) ✓
- Stage 8 (CRM) ✓
- Final status: `pending_approval` with 7 messages

## Outcome

- ✅ Impact: Full SDR outreach pipeline working end-to-end with free OpenRouter model
- 🧪 Tests: TestClient pipeline run → pending_approval with 7 messages (cold_email, linkedin_connection, linkedin_followup, email_followup_1, email_followup_2, email_breakup, call_notes)
- 📁 Files: .env (OPENROUTER_MODEL, SDR_GENERATION_MODEL)
- 🔁 Next prompts: Create campaign from browser UI; approve messages
- 🧠 Reflection: Free model landscape on OpenRouter changes frequently — the 120B Nemotron MoE model is large but slow (~5-6 min per campaign). Consider caching or faster model when available.

## Evaluation notes (flywheel)

- Failure modes observed: Free model availability on OpenRouter is unstable; many previously-listed `:free` models removed without notice
- Graders run and results (PASS/FAIL): Full pipeline PASS (pending_approval + 7 messages)
- Prompt variant (if applicable): null
- Next experiment: Try `openai/gpt-oss-20b:free` as an alternative — similar quality, possibly faster
