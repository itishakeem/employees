---
id: "002"
title: SDR Inbox Reply Handling Strategy ADR
stage: general
date: 2026-07-22
surface: agent
model: claude-sonnet-4-6
feature: SDR-002
branch: 002-sdr-002-outreach
user: Abdul Hakeem
command: /sp.adr reply-handling-strategy
labels: ["adr","sdr-002","gmail","inbox","reply-handling","architecture"]
links:
  spec: SDR-002/specs/001-sdr/spec.md
  ticket: null
  adr: history/adr/001-sdr-inbox-reply-handling-strategy.md
  pr: null
files:
  - history/adr/001-sdr-inbox-reply-handling-strategy.md
tests:
  - null
---

## Prompt

if any company response can SDR check email box to send reply
[followed by /sp.adr reply-handling-strategy]

## Response snapshot

Created ADR-006 documenting the SDR-002 inbox reply handling strategy. (Renumbered from ADR-001 on 2026-07-23 when history/adr/ was consolidated into a single root location alongside BDS-001's ADR-001 through ADR-005.) Decision: scheduled Gmail inbox polling (every 5 min via APScheduler) matched via stored `gmail_thread_id`, AI-drafted response via SDRClaudeClient, human approval gate before send, reply delivered via existing gmail_client.py in the same thread. Alternatives rejected: Pub/Sub (too much infra), fully autonomous reply (too risky for B2B), manual only (defeats automation goal), email forwarding (breaks audit trail).

## Outcome

- ✅ Impact: Architectural decision documented before implementation begins — team aligned on polling-over-webhooks approach and mandatory approval gate
- 🧪 Tests: n/a (ADR stage, no code written)
- 📁 Files: history/adr/001-sdr-inbox-reply-handling-strategy.md
- 🔁 Next prompts: /sp.specify or /sp.plan for the reply-handling feature, then /sp.tasks to break down implementation
- 🧠 Reflection: Polling is the right call for current single-server deployment; Pub/Sub upgrade path is documented as a known future path when real-time handling is needed

## Evaluation notes (flywheel)

- Failure modes observed: none — decision is straightforward given existing infra
- Graders run and results (PASS/FAIL): Significance test PASS — cross-cutting (DB migration + scheduler + UI + Gmail API), multiple alternatives with clear tradeoffs, long-term consequence (shapes how the entire inbound flow is built)
- Prompt variant (if applicable): n/a
- Next experiment: n/a
