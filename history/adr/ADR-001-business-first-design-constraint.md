# ADR-001: Business-First Design Constraint

- **Status:** Accepted
- **Date:** 2026-07-18
- **Feature:** BDS-001 — Business Discovery Specialist (Cross-cutting)
- **Context:** TechNova is building BDS-001, its first Digital Employee. At the constitution
  phase, before any technical architecture is defined, a foundational design constraint must
  be established: should capability design start from available technology and be adapted to
  the business, or must business requirements fully define the employee before any technology
  is selected? The answer determines how every downstream engineering decision is made —
  from memory model to tool selection to API design.

## Decision

**Business First** is adopted as the foundational design constraint for all BDS-001
engineering work and for the TechNova Digital Employee Engineering Framework (TDEF) broadly.

Constraints enforced by this decision:

- **Capability Definition**: Every BDS-001 capability MUST trace back to a documented
  business need from the Digital Employee Blueprint (`BDS-001/employee.md`).
- **Technology Exclusion at Employee Level**: BDS-001 MUST NOT reference, select, or
  recommend specific technology products. Tool categories (e.g., "Search Engine",
  "CRM System") are permitted; product names (e.g., "Google Search", "Salesforce") are
  not — those belong to the Architecture phase.
- **Engineering Derivation Order**: Business Blueprint → Functional Spec (`spec.md`) →
  Architecture (`architecture.md`) → Implementation Plan (`plan.md`) → Tasks (`tasks.md`).
  No phase may precede its upstream input.
- **Traceability Requirement**: Any capability added during implementation that cannot
  be traced to a blueprint requirement MUST be escalated before proceeding.
- **Scope Lock**: The employee's responsibilities and out-of-scope boundaries (as defined
  in §14–15 of the blueprint) MUST NOT be altered by technology convenience. If a chosen
  tool makes an out-of-scope action easier, that does not make the action in-scope.

## Consequences

### Positive

- Engineering effort is never wasted on capabilities the business doesn't need.
- Prevents technology bias from shaping what the employee does or how it behaves.
- Creates a clear rejection criterion: any implementation choice not traceable to a
  business requirement is a scope violation.
- Enables non-technical stakeholders (Sales Manager, Founder) to review and validate
  the employee's behavior without needing to understand the technical implementation.
- Supports TDEF reusability — the same constraint can govern all future Digital Employees.

### Negative

- Slows early engineering velocity because architecture cannot begin until the business
  blueprint is fully approved.
- Requires disciplined enforcement — engineering teams may feel constrained when a
  technically elegant solution exists but lacks a business justification.
- Creates a dependency chain: a change to the business blueprint late in development
  forces re-evaluation of all downstream artifacts.
- May require re-work if the blueprint is under-specified in areas the engineering
  team needs to make decisions about.

## Alternatives Considered

**Alternative A — Technology-First**
Start with a standard AI agent framework (e.g., LangChain, AutoGen) and adapt the
business workflows to fit what the framework supports.

Why rejected: Technology constraints would limit what BDS-001 can do, producing an employee
designed around tool capabilities rather than business needs. This conflicts with TechNova's
core philosophy and would make future Digital Employees inconsistent.

**Alternative B — Hybrid (Parallel Business and Technology Design)**
Design business requirements and architecture simultaneously, allowing each to influence
the other in real time.

Why rejected: Without a clear upstream/downstream order, technology choices creep into
capability definitions. This produces scope ambiguity and makes validation against business
outcomes difficult. Past industry experience shows hybrid approaches lead to feature bloat
and misaligned products.

**Alternative C — Framework-Prescribed**
Adopt a pre-existing Digital Employee or AI agent framework that defines the structure
and let the business requirements fill in the content.

Why rejected: No existing framework aligns with TechNova's TDEF requirements. Adapting to
an external framework's constraints would sacrifice the Business-First principle for
engineering convenience, producing an employee defined by framework limitations rather than
business needs.

## References

- Feature Spec: not yet created — pending `/sp.specify`
- Implementation Plan: not yet created — pending `/sp.plan`
- Related ADRs: none yet
- Constitution: `.specify/memory/constitution.md` — Principle I (Business First)
- Blueprint: `BDS-001/employee.md` — §2 Core Philosophy, §15 Out of Scope, §45 Engineering Handoff
