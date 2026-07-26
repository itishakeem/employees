---
id: 019
title: LinkedIn generation skip-on-failure
stage: green
date: 2026-07-25
surface: agent
model: claude-sonnet-5
feature: 002-sdr-002-outreach
branch: 003-technova-os-platform
user: Abdul Hakeem
command: none
labels: ["bug-fix", "sdr-002", "resilience", "docker"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
 - backend/employees/sdr_002/runtime/orchestrator.py
 - frontend/src/app/(dashboard)/outreach/[id]/page.tsx
 - frontend/src/types/index.ts
tests:
 - python ast.parse sanity check on orchestrator.py
 - npx tsc --noEmit -p tsconfig.json (clean)
---

## Prompt

check create campaign logs. why it breaks and for now skips linkedin

## Response snapshot

Traced the most recent real campaign (851099ee-0644-4713-b885-f167d6a38f0f, created 2026-07-25
03:38:03) through docker logs and the DB. LinkedIn generation (stage 5) actually succeeded twice
("Stage 5: LinkedIn message generated") — the campaign escalated later, at stage "call_notes" (stage
7), with error "Connection error." (the OpenAI SDK's default message for a dropped connection). This
discarded everything already generated (cold email + both LinkedIn messages), since
run_outreach()'s only try/except is one big block around the whole 9-stage pipeline — any single
stage's exception (other than EscalationRequired/BDRValidationError) escalates the entire campaign.

Root cause of "breaks": backend/src/tools/claude_client.py's retry-with-backoff logic only catches
RateLimitError; any other exception (a connection drop, timeout, etc.) propagates on the very first
attempt with zero retries. Combined with orchestrator.py having no per-stage isolation, one transient
network blip to the free OpenRouter model — at ANY stage — throws away all prior successful work for
that campaign.

Asked the user to clarify "for now skips linkedin": specifically wrap Stage 5 (LinkedIn) only, not a
broader per-stage skip policy and not a retry-logic fix (both offered as alternatives). Implemented:
orchestrator.py's Stage 5 call is now wrapped in its own try/except — on failure, logs a warning,
emits a "skipped" progress event, and the pipeline continues to sequence/call_notes/CRM/score instead
of escalating the whole campaign. Added "skipped" as a valid CampaignProgressEvent status
(frontend/src/types/index.ts) and taught the campaign detail page's pipeline-progress UI to render it
distinctly (MinusCircle icon + "(skipped)" label, matching the pattern already used for BDS-001's
StageProgress component) rather than falling through unstyled. Verified the existing
escalation/completion detection logic in the WebSocket handler doesn't misfire on a "skipped" event
(only escalated/failed/complete are treated as terminal).

## Outcome

- ✅ Impact: a LinkedIn generation failure (of any cause — model flakiness, connection error, JSON
  parse failure) no longer discards an entire campaign's cold email and other already-generated
  content; it's now skipped and the pipeline proceeds. The broader "why it breaks" question (no retry
  on connection errors) was diagnosed and explained but intentionally NOT fixed — user chose the
  narrower LinkedIn-only scope.
- 🧪 Tests: ast.parse on orchestrator.py; tsc --noEmit clean. Both api and dashboard Docker images
  rebuilt and restarted; not yet exercised against a live campaign creation (no LinkedIn failure to
  reproduce on demand — the fix is defensive code covering a class of failure, verified by reading and
  type-checking, not by forcing a live LinkedIn failure).
- 📁 Files: orchestrator.py (try/except around stage 5), outreach/[id]/page.tsx (skipped status
  rendering), types/index.ts (CampaignProgressEvent.status union widened).
- 🔁 Next prompts: the retry-logic gap in claude_client.py (RateLimitError-only retry) remains
  unaddressed and will keep causing full-campaign escalations for any OTHER stage that hits a
  transient connection error (call_notes just did) — user was offered this as an option and declined
  it in favor of the narrower LinkedIn fix; worth revisiting if escalations from other stages recur.
- 🧠 Reflection: user's phrasing ("for now skips linkedin") read as an instruction embedded in a
  diagnostic request, not just a description of current behavior — asking a single targeted
  clarifying question (three concrete options: LinkedIn-only, broader per-stage, or fix retries
  instead) resolved the ambiguity in one round-trip rather than guessing and re-doing the work.

## Evaluation notes (flywheel)

- Failure modes observed: single unretried exception at any pipeline stage discards all prior
  successful work for that run (no per-stage isolation, no partial-success persistence path except
  now for LinkedIn specifically).
- Graders run and results (PASS/FAIL): static checks (ast.parse, tsc) — PASS. No live failure
  reproduction (would require intentionally breaking the LLM connection mid-run).
- Prompt variant (if applicable): n/a
- Next experiment (smallest change to try): apply the same skip-on-failure wrapping to stage 6
  (sequence), 7 (call_notes), and 8 (crm) if the user later asks for the broader option — the pattern
  is now established in this file and would be a small, mechanical repeat of the same try/except shape.
