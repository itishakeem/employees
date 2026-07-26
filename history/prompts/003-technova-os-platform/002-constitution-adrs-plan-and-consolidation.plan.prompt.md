---
id: 002
title: Constitution ADRs plan and history consolidation
stage: plan
date: 2026-07-23
surface: agent
model: claude-sonnet-5
feature: 003-technova-os-platform
branch: 003-technova-os-platform
user: Abdul Hakeem
command: /sp.constitution, /sp.adr (x2), /sp.plan
labels: ["platform-architecture", "constitution", "adr", "history-consolidation", "script-fix"]
links:
  spec: specs/003-technova-os-platform/spec.md
  ticket: null
  adr: history/adr/ADR-007-modular-monolith-platform-with-employee-registry.md, history/adr/ADR-008-unified-approval-center-data-model.md, history/adr/ADR-009-worker-redis-scoping.md
  pr: null
files:
 - .specify/scripts/powershell/common.ps1
 - .specify/scripts/powershell/create-new-feature.ps1
 - .specify/memory/constitution.md
 - specs/003-technova-os-platform/plan.md
 - specs/003-technova-os-platform/research.md
 - specs/003-technova-os-platform/data-model.md
 - specs/003-technova-os-platform/quickstart.md
 - specs/003-technova-os-platform/contracts/employee-registry-output.json
 - specs/003-technova-os-platform/contracts/unified-approval-output.json
 - specs/003-technova-os-platform/contracts/unified-approval-decision-request.json
 - specs/003-technova-os-platform/contracts/notification-output.json
 - history/adr/ADR-001-business-first-design-constraint.md (relocated from BDS-001/history/adr)
 - history/adr/ADR-002-layered-memory-architecture.md (relocated)
 - history/adr/ADR-003-agent-technology-stack.md (relocated)
 - history/adr/ADR-004-orchestration-asyncio-replaces-n8n.md (relocated)
 - history/adr/ADR-005-technova-os-v1-presentation-layer.md (relocated)
 - history/adr/ADR-006-sdr-inbox-reply-handling-strategy.md (relocated + renumbered from ADR-001)
 - history/adr/ADR-007-modular-monolith-platform-with-employee-registry.md (new)
 - history/adr/ADR-008-unified-approval-center-data-model.md (new)
 - history/adr/ADR-009-worker-redis-scoping.md (new)
 - specs/002-sdr-002-outreach/* (consolidated from specs/001-bds-001-discovery/001-sdr and SDR-002/specs)
 - history/prompts/001-bds-001-discovery/* (consolidated from BDS-001/history/prompts and history/prompts/BDS-001)
 - history/prompts/002-sdr-002-outreach/* (consolidated from SDR-002/history/prompts and history/prompts/SDR-002, renumbered 013-016 for the collision)
 - history/prompts/constitution/* (renumbered 001-003 to merge BDS-001's and root's constitution PHRs)
tests:
 - none (planning/documentation stage; no application code changed)
---

## Prompt

Continuation of the same mission directive recorded verbatim in PHR 001. This step covers the remaining Phase 0 planning work executed in direct response to that mission: amend the constitution with a new Platform Architecture section, document the resulting architectural decisions as ADRs, produce the Phase 0/1 implementation plan artifacts (plan.md, research.md, data-model.md, contracts/, quickstart.md), fix a script bug discovered while doing so, and consolidate the specs/ and history/ directories that a prior audit had found scattered across three-to-four locations (an explicit item in the approved plan-mode document, `C:\Users\USER\.claude\plans\mellow-finding-milner.md`, Phase 0 step 5). No separate user message was sent for this step; it is the agent's own sequencing of the single mission directive into SDD stages, per CLAUDE.md's "only begin coding after the documentation reflects the new architecture."

## Response snapshot

1. **Script fix** (found necessary before `/sp.specify` would work correctly, done first): `common.ps1`'s `Get-FeatureDir`/`Get-CurrentBranch` and `create-new-feature.ps1` hardcoded `BDS-001/specs` and `BDS-001/history/prompts` instead of the real repo-root paths — exactly the audit-flagged bug. Fixed both, plus a second, previously-undetected bug in the same function: a `Join-Path` call with 4 positional arguments, which errors under Windows PowerShell 5.1 (only supports 2). Verified the fix by re-running `create-new-feature.ps1`, which correctly created `specs/003-technova-os-platform/` and `history/prompts/003-technova-os-platform/` at the repo root.
2. **Constitution**: amended `.specify/memory/constitution.md` 1.1.0 → 1.2.0 (MINOR), adding Part IV — Platform Architecture with five new principles (XIII Modular Monolith Not Fragmented Services, XIV Registry-Only Employee Discovery, XV One Approval Center, XVI Safe by Default, XVII No Silent Failure), each with guardrails and a rationale tracing back to a specific current-state problem (e.g. Principle XIV's rationale cites the actual hardcoded `Sidebar.tsx` array and the `de.id = 'sdr-002'` SQL join hack).
3. **Plan artifacts**: `plan.md` (Technical Context, a Constitution Check gate table mapping each new principle to how the design satisfies it, the target source tree, and a 6-phase delivery summary), `research.md` (decisions + rejected alternatives for employee discovery, worker/Redis scoping, the unified approvals model, memory unification, WebSocket unification, sandbox mode, and error handling — all resolved from the approved plan-mode session's verified findings, so zero `NEEDS CLARIFICATION` markers), `data-model.md` (new/changed entities: extended `digital_employees`, new `approvals`, new `notifications`), 4 new JSON Schema contracts, `quickstart.md`.
4. **ADRs**: `create-adr.sh` referenced by the `/sp.adr` command does not exist anywhere in the repo (confirmed by search — only PowerShell scripts exist), so ADRs were authored directly against `adr-template.md`'s structure. Before adding new ones, resolved a real ID collision the consolidation would otherwise have made worse: `history/adr/001-sdr-inbox-reply-handling-strategy.md` (root) and `BDS-001/history/adr/ADR-001-business-first-design-constraint.md` were two different decisions both identified as "ADR-001." Relocated all 5 BDS-001 ADRs into `history/adr/` unchanged (their internal cross-references to each other stayed valid), and renumbered the single SDR one to ADR-006 (lower-risk than renumbering 5 cross-referenced files), updating its heading and the one PHR that referenced it by number. Then wrote 3 new ADRs: ADR-007 (Modular Monolith Platform with Employee Registry), ADR-008 (Unified Approval Center Data Model), ADR-009 (Worker/Redis Scoping — job store only, not a task queue).
5. **Specs/history consolidation**: moved `specs/001-bds-001-discovery/001-sdr/*` (untracked, content-identical to the abandoned `SDR-002/specs/002-sdr-002-outreach/` migration attempt per a prior audit) to the canonical `specs/002-sdr-002-outreach/`; deleted the confirmed-duplicate `SDR-002/specs/contracts/*.json` (byte-diffed identical first) and the stale unfilled `SDR-002/specs/002-sdr-002-outreach/plan.md` template stub. Merged all 4 scattered PHR history locations (`BDS-001/history/prompts/`, root `history/prompts/BDS-001/`, `SDR-002/history/prompts/`, root `history/prompts/SDR-002/`) into single canonical `history/prompts/001-bds-001-discovery/` (20 files, sequential) and `history/prompts/002-sdr-002-outreach/` (16 files, sequential) folders, renumbering the actual PHR-001 collision found in the SDR-002 set (root's 4 files became 013-016, continuing after the other location's 001-012).

## Outcome

- ✅ Impact: Phase 0 (planning docs) of the approved 6-phase migration is complete: constitution, 9 ADRs (6 relocated + 3 new), full `/sp.plan` artifact set, and the specs/history scatter identified in the prior audit is now consolidated into single canonical locations with the create-new-feature tooling bug fixed so it can't recur.
- 🧪 Tests: none — no application code touched in this step; verification was structural (re-ran the fixed PowerShell script, byte-diffed duplicate files before deleting one copy, grepped for dangling path references after each move).
- 📁 Files: see `files:` front matter above.
- 🔁 Next prompts: `/sp.tasks` for Phase 1 (mechanical restructure) task breakdown, then execute Phase 1 itself (the `git mv` of `BDS-001/backend`→`backend/`, `BDS-001/frontend`→`frontend/`, `SDR-002/backend/sdr`→`backend/employees/sdr_002/`) as its own gated unit of work.
- 🧠 Reflection: Doing the history/specs consolidation now, before Phase 1's code move, kept the two migrations from compounding — Phase 1 will only need to worry about code paths, not also untangle which of four PHR folders is canonical. The ID-collision discovery (two different "ADR-001"s, two different PHR "SDR-002/001"s) reinforces that "consolidate history" wasn't cosmetic; a collision like that actively erases traceability if left alone.

## Evaluation notes (flywheel)

- Failure modes observed: `git mv` failed twice for reasons that weren't really failures — once because a target directory was untracked (`fatal: not under version control`) and once because a nested directory git considered "empty" from its index perspective (`fatal: source directory is empty`) despite `find` showing real files; both were untracked-new-file cases correctly requiring a plain filesystem move instead of `git mv`. Diagnosed via `git status --short` per-path before retrying rather than guessing.
- Graders run and results (PASS/FAIL): Constitution Check gate in plan.md — PASS (all 6 rows, by design, re-checked post-Phase-1-design). ADR significance test (impact / alternatives / scope, all three required) — applied to all 3 new ADRs, PASS.
- Prompt variant (if applicable): n/a
- Next experiment (smallest change to try): n/a
