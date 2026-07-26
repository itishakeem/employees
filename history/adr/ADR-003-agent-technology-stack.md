# ADR-003: AI Agent Technology Stack

- **Status:** Partially Superseded — orchestration component superseded by ADR-004 (2026-07-19); reasoning engine (Claude) and web research (Tavily) decisions remain Accepted
- **Date:** 2026-07-18
- **Feature:** BDS-001 — Business Discovery Specialist
- **Context:** BDS-001 is a Digital Employee: an AI agent that executes a structured
  10-stage research workflow, reasons about business operations, and produces structured
  reports. The engineering team must choose the orchestration layer (how stages run and
  connect), the reasoning engine (what LLM performs analysis), the agent language runtime
  (what glue code wires it together), and the web research tool (how public information
  is retrieved). These choices are tightly coupled — changing the orchestration framework
  typically requires rewriting the agent's stage routing, tool calls, and escalation logic.
  They are documented together as one decision cluster.

## Decision

BDS-001's agent stack is:

- **Orchestration**: n8n (self-hosted or cloud). The 10-stage SOP is implemented as
  an n8n workflow with one node-group per stage. n8n handles stage routing, conditional
  branches (escalate vs. proceed), workflow pause/resume on human escalation, and the
  weekly summary trigger.

- **Reasoning Engine**: Claude API (claude-sonnet-4-6). Each discovery stage uses a
  dedicated system prompt (stored in `src/prompts/`) that defines BDS-001's identity,
  guardrails, and stage-specific reasoning instructions. Claude performs all business
  analysis, bottleneck identification, opportunity evaluation, and report generation.

- **Agent Runtime**: Python 3.12. Python modules in `src/` handle memory layer access,
  tool orchestration (Tavily calls, schema validation, confidence scoring), and the
  JSON → Markdown report renderer. n8n calls Python via HTTP nodes or subprocess where
  complex logic is not achievable in native n8n nodes.

- **Web Research Tool**: Tavily Search API. Provides structured search results with
  source URLs, content snippets, and recency metadata — mapping directly to the
  `SourceCitation` entity required by `BusinessProfile` and `Bottleneck` schemas.

## Consequences

### Positive

- n8n's visual workflow editor makes the 10-stage SOP inspectable and modifiable by
  non-engineers. TechNova's Sales Manager can understand the workflow without reading code.
- n8n natively supports workflow pause/resume, which is the required pattern for human
  escalation (pause at stage N, await webhook callback, resume).
- Claude API (claude-sonnet-4-6) delivers the reasoning depth required for business
  analysis without requiring TechNova to host or fine-tune a model.
- Separating prompts into `src/prompts/` files means reasoning instructions can be updated
  without redeploying the orchestration workflow.
- Tavily returns citation-ready structured data, directly satisfying the evidence requirement
  in FR-010 and FR-014 without additional parsing.
- Python 3.12 has mature libraries for fuzzy string matching (`rapidfuzz`), JSON schema
  validation (`jsonschema`), and PostgreSQL access (`psycopg2`) needed by the memory and
  scoring modules.

### Negative

- Coupling to Claude API (Anthropic) for reasoning. If pricing changes significantly or
  API availability drops, the reasoning engine cannot be swapped without rewriting all
  stage prompts in a different format.
- n8n workflow JSON is not diff-friendly in Git — workflow changes are hard to review in
  pull requests compared to code. Team must export n8n workflow JSON on every change.
- Python + n8n creates a polyglot system. Engineers need familiarity with both n8n's node
  system and Python. Context-switching overhead compared to a pure-code agent.
- Tavily API is a paid external dependency. Outages or pricing changes affect BDS-001's
  core discovery capability. A secondary fallback research method must be maintained.
- n8n's Data Store has limited querying capability — complex episodic memory queries
  may require migration as the discovery record count grows (see ADR-002 consequence).

## Alternatives Considered

**Alternative A — LangChain + Python (Pure Code Agent)**
Implement BDS-001 entirely in Python using LangChain for orchestration, tool use, and
memory management, without n8n.

Why rejected: LangChain adds significant abstraction overhead for a well-defined, sequential
10-stage workflow. The escalation pause/resume pattern (required by FR-022) is difficult
to implement reliably in LangChain without custom state persistence. The visual inspectability
benefit of n8n (Sales Manager can understand the workflow) is lost. LangChain's memory
abstractions (BufferMemory, VectorStoreMemory) do not map cleanly to the four-layer memory
model defined in the blueprint.

**Alternative B — AutoGen / Microsoft Semantic Kernel**
Use a multi-agent framework where each discovery stage is a specialised sub-agent.

Why rejected: BDS-001's workflow is sequential and deterministic (Stage N always follows
Stage N-1 unless escalation fires), not a case where autonomous agent-to-agent negotiation
adds value. Multi-agent frameworks introduce non-determinism that makes testing and
auditing more difficult. The constitution's Critical Thinking principle requires predictable
reasoning paths, not emergent agent behaviour.

**Alternative C — Custom n8n + GPT-4o (OpenAI)**
Same orchestration stack but using OpenAI's GPT-4o as the reasoning engine.

Why rejected: TechNova is an Anthropic-aligned organisation (using Claude Code for
engineering tooling). Claude's extended context window and nuanced instruction-following
are well-suited to the long business analysis prompts required by Stages 6–10. Switching
to GPT-4o would require revalidating all prompts and creates a two-vendor LLM dependency
with no clear quality advantage for the business analysis use case.

**Alternative D — Zapier (No-Code Orchestration)**
Use Zapier instead of n8n for workflow orchestration.

Why rejected: Zapier lacks workflow pause/resume on human input (required for the escalation
pattern). Zapier's Python/code step capabilities are significantly more limited than n8n's
Code node and HTTP Request node. Self-hosted n8n gives TechNova full data residency control,
which is important given that BDS-001 processes business intelligence about prospective clients.

## References

- Feature Spec: `specs/001-bds-001-discovery/spec.md` — FR-001 through FR-029
- Implementation Plan: `specs/001-bds-001-discovery/plan.md` — §Technical Context, §Architecture Overview
- Research: `specs/001-bds-001-discovery/research.md` — §Decision 1 (Web Research), §Decision 3 (Memory)
- Related ADRs: ADR-001 (Business First — stack choices must not constrain BDS-001's business capabilities), ADR-002 (Layered Memory — PostgreSQL and n8n Data Store are part of this stack)
