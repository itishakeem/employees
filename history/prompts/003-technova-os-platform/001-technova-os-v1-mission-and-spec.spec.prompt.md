---
id: 001
title: TechNova OS v1 mission and spec
stage: spec
date: 2026-07-23
surface: agent
model: claude-sonnet-5
feature: 003-technova-os-platform
branch: 003-technova-os-platform
user: Abdul Hakeem
command: none (direct mission directive, followed by /sp.specify)
labels: ["platform-architecture", "modular-monolith", "employee-registry", "approval-center"]
links:
  spec: specs/003-technova-os-platform/spec.md
  ticket: null
  adr: null
  pr: null
files:
 - specs/003-technova-os-platform/spec.md
 - specs/003-technova-os-platform/checklists/requirements.md
tests:
 - none (spec authoring stage; no code changes)
---

## Prompt

```text
# Mission

You are the Lead Software Architect and Principal AI Engineer for TechNova OS.

Your responsibility is NOT to add random features.

Your responsibility is to stabilize the current platform and prepare it as a production-quality Digital Workforce Operating System for my personal daily use.

The long-term vision is TechNova OS, where multiple Digital Employees work together through one unified application.

Current employees:

- BDS-001 (Business Discovery Specialist)
- SDR-002 (Sales Development Representative)

These are no longer prototypes.

Treat them as production Digital Employees.

---

# Current Goal

Deliver TechNova OS v1.

By the end of this work I should have two fully functional Digital Employees running inside one application.

This is NOT a collection of separate projects.

This is ONE platform.

---

# Architecture Direction

Refactor the architecture into a clean modular monolith.

DO NOT build one backend per employee.

DO NOT duplicate infrastructure.

DO NOT create isolated applications.

Instead build:

TechNova OS

    Dashboard

        ↓

    FastAPI Backend

        ↓

    Employee Runtime

        ├── BDS-001

        └── SDR-002

        ↓

    Shared Services

        Memory

        Reasoning

        Reports

        Notifications

        Approvals

        Tools

        Database

Every Digital Employee should simply register itself with the runtime.

Future employees should require minimal infrastructure changes.

Adding Employee #3 should mostly consist of:

- employee blueprint
- prompts
- skills
- configuration
- registration

The platform should already support this.

---

# Employee Registry

Introduce a proper Employee Registry.

Avoid hardcoded navigation.

Avoid hardcoded employee definitions.

The dashboard should automatically discover registered Digital Employees.

Every employee should expose metadata such as:

- id
- name
- role
- mission
- status
- capabilities
- current assignment
- current stage
- health
- version

The dashboard should render employees from this registry.

---

# Dashboard

Build TechNova OS rather than employee-specific pages.

The dashboard should manage Digital Employees.

Implement:

Dashboard

Employees

Assignments

Companies

Reports

Approvals

Memory

Analytics

Settings

The UI should feel like operating a digital workforce rather than an AI chatbot.

---

# Employee Pages

For every employee provide:

Overview

Status

Mission

Current Assignment

Current Stage

Progress

Recent Activity

Performance

Memory Summary

Generated Outputs

Logs

Approvals (if applicable)

---

# Unified Approval Center

Create one Approval Center.

Do NOT create approval pages per employee.

All human approval tasks should appear in one queue.

Examples:

BDS Escalations

SDR Outreach

Future Finance approvals

Future Recruiter approvals

Every approval should show:

Employee

Reason

Confidence

Preview

Approve

Edit

Reject

Retry

---

# Shared Services

Move common logic into reusable shared modules.

Examples:

Authentication

Employee Runtime

Assignment Engine

Approval Engine

Notification Service

Memory Manager

Reasoning Engine

LLM Provider

Prompt Manager

Report Engine

Storage

Event Bus

WebSocket Manager

No duplicated implementations between BDS and SDR.

---

# Backend

Maintain a single FastAPI application.

Keep a modular architecture.

Each employee should register routers and services through the runtime.

Avoid sys.path hacks.

Avoid cross-project imports.

Avoid duplicated API layers.

---

# Frontend

Maintain one Next.js application.

The frontend should communicate only with FastAPI.

Never communicate directly with:

Claude

OpenAI

Tavily

Database

Everything goes through the backend.

---

# Audit Fixes

Review the previous system audit and resolve every production issue.

Highest priority:

1.

Fix silent Gmail failures.

Failed sends must become visible.

Store failure reason.

Retry support.

Dashboard visibility.

2.

Implement Sandbox/Test Mode.

Real emails must never be sent accidentally.

Default should be safe.

3.

Fix broken API contracts.

Align implementation with published contracts.

4.

Fix failing tests.

No known regressions should remain.

5.

Complete follow-up sequence sending.

The current implementation generates sequences but never executes them.

Finish this workflow.

6.

Implement global exception handling.

7.

Implement frontend error states.

8.

Remove dead code.

9.

Remove obsolete folders.

10.

Remove duplicated configuration.

11.

Consolidate documentation.

12.

Consolidate history.

13.

Preserve backward compatibility where possible.

---

# Stability

Prioritize reliability over new features.

No silent failures.

No hidden exceptions.

No broken state transitions.

No duplicated code.

No temporary hacks.

No placeholder implementations.

---

# Docker

The entire platform must run locally.

Use Docker Compose.

The local environment should include:

FastAPI

Next.js

PostgreSQL

Redis

Worker

Everything should start with a single command.

No dependency on n8n.

n8n is postponed for future integration.

---

# Coding Standards

Maintain strict separation between:

UI

API

Runtime

Domain

Reasoning

Memory

Infrastructure

Tools

Keep business logic independent from LLM providers.

LLMs should only provide reasoning assistance.

Business rules belong in code.

---

# SDD Process

Before implementation:

Review all existing documentation.

Update:

spec.md

plan.md

tasks.md

Architecture documentation

Only begin coding after the documentation reflects the new architecture.

Keep every implementation aligned with the updated specifications.

---

# Definition of Done

By the end of this work TechNova OS should provide:

✓ One unified FastAPI backend

✓ One unified Next.js dashboard

✓ BDS-001 fully operational

✓ SDR-002 fully operational

✓ Employee Registry

✓ Assignment Management

✓ Unified Approval Center

✓ Memory Explorer

✓ Reports

✓ Analytics

✓ Sandbox Mode

✓ Reliable Gmail sending

✓ Follow-up automation

✓ WebSocket live updates

✓ Clean modular architecture

✓ Local Docker deployment

✓ No critical audit issues remaining

✓ Ready for Employee #3

Do not rush implementation.

Think like a Principal Architect.

Prefer maintainability, extensibility, and production reliability over quick fixes.

The final result should feel like a professional Digital Workforce Operating System rather than two separate AI agent projects.
```

(Followed, in the same turn, by explicit approval of a plan-mode architecture plan at `C:\Users\USER\.claude\plans\mellow-finding-milner.md`, then `/sp.specify` with a condensed restatement of the above as the feature description for `specs/003-technova-os-platform/`.)

## Response snapshot

Entered plan mode; ran two parallel Explore agents (infra/shared-service landscape; frontend build structure and spec/branch conventions) plus one Plan-review agent to validate a proposed modular-monolith target architecture against the real codebase — surfacing corrections the plan text alone would have missed (docker-compose.yml already references a not-yet-existing `./frontend` build context; migrations already run through `010_report_and_resume.sql`, not `007`; a `digital_employees` registry table already exists, seeded only for `bds-001`, with a hardcoded `sdr-002` join hack standing in for a second seed row). Wrote and got approval on a 6-phase migration plan. Then authored `specs/003-technova-os-platform/spec.md`: 5 prioritized user stories (unified dashboard, unified approval center, safe-by-default + no-silent-failure sending, registry-only employee #3 onboarding, one-command local Docker), 18 functional requirements, 6 key entities, 7 measurable success criteria — deliberately technology-agnostic (no framework names in requirements/scenarios, per spec-template guidance). Self-validated against the quality checklist; all items passed with no `[NEEDS CLARIFICATION]` markers, since the mission directive and approved plan already resolved the open architectural questions.

## Outcome

- ✅ Impact: Established the canonical, versioned requirements document for the whole TechNova OS v1 initiative; everything downstream (constitution amendment, ADRs, plan.md, tasks.md) traces back to this spec.
- 🧪 Tests: none (spec stage)
- 📁 Files: specs/003-technova-os-platform/spec.md, specs/003-technova-os-platform/checklists/requirements.md
- 🔁 Next prompts: /sp.plan, /sp.constitution (Part IV), /sp.adr, /sp.tasks — all executed later in this same session (see PHR 002).
- 🧠 Reflection: The user's mission text was itself close to plan-mode-quality architecture direction; the main value-add here was verifying it against the actual repo state (via Explore/Plan agents) rather than transcribing it uncritically — several details in the eventual plan (migration numbering, the existing broken docker-compose service, the already-partially-built registry table) came from that verification step, not from the prompt.

## Evaluation notes (flywheel)

- Failure modes observed: none blocking; the create-new-feature.ps1 / common.ps1 scripts had a pre-existing bug (hardcoded `BDS-001/specs` and `BDS-001/history/prompts` paths, plus a PowerShell 5.1-incompatible multi-argument `Join-Path` call) that would have silently misplaced this and every future spec — caught and fixed before running `/sp.specify` (see PHR 002).
- Graders run and results (PASS/FAIL): spec quality checklist — PASS (all items, first pass).
- Prompt variant (if applicable): n/a
- Next experiment (smallest change to try): n/a
