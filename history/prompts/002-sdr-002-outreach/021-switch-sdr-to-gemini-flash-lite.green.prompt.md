---
id: 021
title: Switch SDR to Google Gemini flash-lite
stage: green
date: 2026-07-26
surface: agent
model: claude-opus-4-8
feature: 002-sdr-002-outreach
branch: 003-technova-os-platform
user: Abdul Hakeem
command: none
labels: ["config", "sdr-002", "gemini", "bug-fix", "provider"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
 - backend/src/config.py
 - backend/employees/sdr_002/tools/claude_client.py
 - backend/employees/sdr_002/validation/structural.py
 - .env
 - .env.example
tests:
 - Live SDR campaign on gemini-2.5-flash-lite → pending_approval, all 7 message types, confidence 90,
   full pipeline in seconds (vs ~15-20 min on the free OpenRouter model)
 - pytest backend/tests (112 passed, 46 skipped)
---

## Prompt

use google api key and cheapest and fastes model for SDR here is key: AQ.Ab8RN6L...

## Response snapshot

Tested the Google key against Gemini's OpenAI-compatible endpoint
(https://generativelanguage.googleapis.com/v1beta/openai/). gemini-2.5-flash-lite returned "OK";
gemini-2.0-flash-lite / gemini-2.0-flash hit free-tier 429 quota, gemini-1.5-flash-8b 404. So
gemini-2.5-flash-lite is the cheapest+fastest working tier.

Wired it in without a new SDK — Gemini's OpenAI-compatible layer reuses the existing OpenAI client
path:
- config.py: added sdr_google_api_key (SDR_GOOGLE_API_KEY env).
- SDRClaudeClient: provider priority now Google → OpenRouter → shared default; when the Google key is
  set it points the OpenAI client at Google's base URL with the gemini model. Retryable exceptions
  cover rate-limit/connection/timeout/5xx (the free Gemini tier 429s intermittently; auto-retried).
- .env: SDR_GOOGLE_API_KEY + SDR_GENERATION_MODEL=gemini-2.5-flash-lite (OpenRouter key kept as
  documented fallback, unused while Google key is set).

First Gemini campaign completed but with only 5/7 messages — LinkedIn was skipped. Traced to a real
brittle-validation bug: LinkedInShortContent's structural validator required the MODEL to self-report
an accurate char_count matching message_body length (±5). Gemini reported 246 vs actual length →
failed all 3 attempts → skipped (graceful, per the earlier skip-on-failure guard, but wrong).
LLMs can't reliably count characters, and the real 300-char LinkedIn limit is already enforced against
the actual message_body in the content validator. Fixed by making char_count optional and untrusted
(dropped the mismatch validator). Re-ran: all 7 messages generated, LinkedIn 192 chars, confidence 90,
full pipeline in seconds.

## Outcome

- ✅ Impact: SDR-002 runs on Google gemini-2.5-flash-lite — dramatically faster (~seconds vs ~15-20
  min) and more reliable JSON than the free OpenRouter 20B model. LinkedIn messages generate instead of
  being skipped. BDS-001 is untouched (still on its own OPENROUTER config).
- 🧪 Tests: 112 passed / 46 skipped; live campaign pending_approval with 7 messages + sequence + CRM.
- 📁 Files: config.py, sdr_002/tools/claude_client.py (Google provider), validation/structural.py
  (char_count untrusted), .env, .env.example.
- 🔁 Next prompts: consider using the same Google/Gemini path for BDS-001 too if the user wants both
  FTEs off the slow free model; the free Gemini tier still 429s occasionally (auto-retried) — a billed
  key would remove that.
- 🧠 Reflection: "require the LLM to self-report a length and validate it" is an anti-pattern that only
  surfaced when switching models — the old free model happened to report close-enough counts. Deriving
  or ignoring model-reported counts (and validating the real artifact) is the robust pattern.

## Evaluation notes (flywheel)

- Failure modes observed: model-self-reported char_count mismatch failing structural validation across
  providers; free-tier 429 quota on some Gemini models (handled by model choice + retry).
- Graders run and results (PASS/FAIL): pytest PASS; live Gemini campaign PASS (7 messages, fast).
- Prompt variant (if applicable): n/a
- Next experiment (smallest change to try): add a structural-validation test feeding a wrong char_count
  to lock in that valid LinkedIn bodies pass regardless of the model's self-reported count.
