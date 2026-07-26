---
id: "002"
title: Move SDR Spec to BDS-001 Discovery Folder
stage: general
date: 2026-07-21
surface: agent
model: claude-sonnet-4-6
feature: SDR-002
branch: 002-sdr-002-outreach
user: Abdul Hakeem
command: inline
labels: ["reorganization", "sdr-002", "specs"]
links:
  spec: specs/001-bds-001-discovery/001-sdr/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - specs/001-bds-001-discovery/001-sdr/spec.md
  - specs/001-bds-001-discovery/001-sdr/checklists/requirements.md
tests:
  - n/a
---

## Prompt

move sdr specs inside this folder: specs\001-bds-001-discovery\001-sdr

## Response snapshot

Moved SDR-002 spec and checklist from `SDR-002/specs/002-sdr-002-outreach/` to
`specs/001-bds-001-discovery/001-sdr/`. Old directory removed. Files verified in place.

## Outcome

- ✅ Impact: SDR-002 spec now lives alongside BDS-001 discovery artifacts under the unified specs tree.
- 🧪 Tests: n/a
- 📁 Files: specs/001-bds-001-discovery/001-sdr/spec.md, specs/001-bds-001-discovery/001-sdr/checklists/requirements.md
- 🔁 Next prompts: /sp.plan for SDR-002 (targeting specs/001-bds-001-discovery/001-sdr/spec.md)
- 🧠 Reflection: Nesting SDR under BDS-001 discovery reflects that SDR-002 is a downstream consumer of BDS-001 output — the folder hierarchy now mirrors the data flow.

## Evaluation notes (flywheel)

- Failure modes observed: none
- Graders run and results (PASS/FAIL): n/a
- Prompt variant (if applicable): n/a
- Next experiment (smallest change to try): n/a
