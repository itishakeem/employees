---
id: "015"
title: ADR Orchestration and Presentation Layer
stage: plan
date: 2026-07-19
surface: agent
model: claude-fable-5
feature: 001-bds-001-discovery
branch: 001-bds-001-discovery
user: Abdul Hakeem
command: /sp.adr orchestrator-asyncio-vs-n8n
labels: ["adr", "orchestration", "asyncio", "n8n", "fastapi", "nextjs", "dashboard", "architecture"]
links:
  spec: specs/001-bds-001-discovery/spec.md
  ticket: null
  adr: history/adr/ADR-004-orchestration-asyncio-replaces-n8n.md
  pr: null
files:
  - history/adr/ADR-004-orchestration-asyncio-replaces-n8n.md
  - history/adr/ADR-005-technova-os-v1-presentation-layer.md
  - history/adr/ADR-003-agent-technology-stack.md
tests:
  - (no tests — ADR documentation phase)
---

## Prompt

/sp.adr orchestrator-asyncio-vs-n8n

(User invoked the ADR skill after the previous session flagged the orchestration decision as
architecturally significant. The hint "orchestrator-asyncio-vs-n8n" signals the primary
decision cluster to document.)

## Response snapshot

Executed 6-step ADR workflow:

1. Loaded planning context via check-prerequisites.ps1 → FEATURE_DIR = specs/001-bds-001-discovery/
2. Extracted 2 architectural decision clusters from plan.md v2:
   - Cluster A: Orchestration — asyncio background task + APScheduler + direct function import replaces n8n workflow runner
   - Cluster B: Presentation Layer — Next.js 15 + FastAPI + JWT httpOnly cookies + digital_employees registry
3. Checked existing ADRs (001, 002, 003):
   - ADR-003 partially conflicts: it adopted n8n as orchestrator; Cluster A supersedes that component
4. Both clusters passed the 3-gate significance test (impact, alternatives, scope)
5. Created:
   - ADR-004 (Orchestration: asyncio replaces n8n) — includes 4 alternatives considered
   - ADR-005 (TechNova OS v1 Presentation Layer) — includes 6 alternatives considered
   - Updated ADR-003 status to "Partially Superseded"
6. PHR created (this file)

## Outcome

- ✅ Impact: Two new ADRs permanently document the rationale for the two biggest architectural shifts in TechNova OS v1. Engineers joining the project can understand why n8n was removed and why the specific frontend stack was chosen.
- 🧪 Tests: n/a (documentation phase)
- 📁 Files: history/adr/ADR-004-orchestration-asyncio-replaces-n8n.md, history/adr/ADR-005-technova-os-v1-presentation-layer.md, history/adr/ADR-003-agent-technology-stack.md (status updated)
- 🔁 Next prompts: /sp.implement to begin Phase 10 (FastAPI Backend, T104–T127)
- 🧠 Reflection: ADR-004's most important consequence to flag is the "shared fate" risk: if the FastAPI server crashes mid-discovery, the asyncio background task is lost. This is documented in the negative consequences and the mitigation (stage persisted to PostgreSQL after each stage) is noted. ADR-005's key architectural constraint is the strict API boundary — enforced by T163 grep audit in Phase 12, not just by convention.

## Evaluation notes (flywheel)

- Failure modes observed: none
- Graders run and results: both clusters passed the 3-gate significance test (impact ✅, alternatives ✅, scope ✅); no over-granular ADRs produced
- Prompt variant: n/a
- Next experiment: n/a
