# Research: BDS-001 Business Discovery Specialist

**Branch**: `001-bds-001-discovery` | **Date**: 2026-07-18
**Phase**: Phase 0 — Resolve all NEEDS CLARIFICATION from Technical Context

All unknowns from the Technical Context in plan.md are resolved below. No NEEDS CLARIFICATION
markers remain after this document.

---

## Decision 1: Web Research Method

**Unknown**: How does BDS-001 discover and retrieve publicly available business information?

**Decision**: Tavily Search API as the primary web research tool, with direct website
crawling as a secondary fallback for specific company URLs discovered through Tavily.

**Rationale**:
- Tavily returns structured search results with source URLs and snippets, enabling
  citation-ready evidence with minimal post-processing.
- Tavily supports domain-scoped searches (e.g., site:linkedin.com + company name) which
  is needed for decision maker identification (FR-011).
- Returns source recency metadata, which is required for the confidence scoring
  calculation (source recency is a confidence factor).
- Unlike raw web scraping, Tavily provides structured data that maps cleanly to the
  BusinessProfile entity fields.

**Alternatives considered**:

| Alternative | Why Rejected |
|-------------|-------------|
| Direct web scraping (BeautifulSoup/Playwright) | High maintenance cost; frequent breakage as sites update; poor structured output; no built-in citation metadata |
| SerpAPI / Google Search JSON API | Returns links but not extracted content; requires additional crawling layer; higher cost per search |
| LinkedIn API | Restricted to approved partners; cannot be used for open business discovery without partnership agreement |
| Manual search tooling | Violates the automation requirement; not scalable to 10+ companies per day |

---

## Decision 2: Confidence Scoring System

**Unknown**: How is the confidence score calculated and what is the escalation threshold?

**Decision**: 5-factor weighted confidence score on a 0.0–1.0 scale. Escalation threshold
is configurable by the Sales Manager at deployment (default: 0.60).

**Score Formula**:

```
confidence = (
  source_count_score   × 0.30 +
  source_recency_score × 0.25 +
  source_credibility_score × 0.25 +
  internal_consistency_score × 0.15 +
  evidence_completeness_score × 0.05
)
```

**Factor Definitions**:

| Factor | Weight | Scoring Rule |
|--------|--------|-------------|
| Source count | 0.30 | 1 source = 0.3, 2 sources = 0.6, 3+ sources = 1.0 |
| Source recency | 0.25 | < 6 months = 1.0, 6–18 months = 0.7, 18–36 months = 0.4, > 36 months = 0.1 |
| Source credibility | 0.25 | Official company site = 1.0, news/industry = 0.8, social media = 0.5, unknown = 0.2 |
| Internal consistency | 0.15 | All sources agree = 1.0, minor conflict = 0.5, major conflict = 0.0 (triggers escalation) |
| Evidence completeness | 0.05 | Percentage of required evidence fields populated |

**Threshold rationale**: 0.60 default means a recommendation must be supported by at least
2 sources with reasonable recency to proceed without escalation. Sales Manager can raise
this for high-value accounts or lower it for early-stage pipeline building.

**Alternatives considered**:

| Alternative | Why Rejected |
|-------------|-------------|
| Binary confident/not-confident flag | Too coarse; loses nuance about WHY confidence is low |
| Single-factor (source count only) | Ignores outdated information problem; a finding with 3 old sources could be less reliable than 1 recent official source |
| ML-based confidence scoring | Requires labelled historical data that does not yet exist; over-engineering for v1.0 |

---

## Decision 3: Memory Architecture

**Unknown**: How are the four memory types (working, long-term, episodic, semantic) persisted
and retrieved?

**Decision**: Layered storage using n8n Data Store for session-adjacent data (episodic) and
PostgreSQL for persistent knowledge (long-term, semantic). Working memory is held in Claude's
active conversation context.

**Layer Design**:

| Memory Type | Storage | Scope | Lifecycle |
|-------------|---------|-------|-----------|
| Working | Claude API conversation context | Single discovery session | Cleared after report delivery |
| Episodic | n8n Data Store | All past discoveries | Persistent; updated after each completed session |
| Long-term | PostgreSQL | Organisation-wide knowledge | Persistent; updated weekly via review |
| Semantic | PostgreSQL | Industry/domain knowledge | Persistent; updated monthly or on new industry added |

**Duplicate detection**: When Stage 2 (Company Discovery) completes, episodic memory is
queried by company domain (exact match) and company name (fuzzy match ≥85% similarity using
token sort ratio). A match triggers the "previously researched" flag and surfaces prior findings.

**Alternatives considered**:

| Alternative | Why Rejected |
|-------------|-------------|
| Single flat database for all memory types | Conflates session data (volatile) with organisational knowledge (persistent); harder to version and audit |
| Vector database (Pinecone/Weaviate) for all memory | Over-engineered for v1.0; semantic search on structured business entities can be handled with PostgreSQL full-text search and basic fuzzy matching |
| File-based memory (JSON files) | No transactional safety; concurrent access issues if multiple discoveries run in parallel |

---

## Decision 4: Human Escalation Channel

**Unknown**: How does BDS-001 notify humans when escalation is required?

**Decision**: n8n notification node with the escalation channel (email, Slack webhook,
or custom webhook) configured by the Sales Manager during deployment. The escalation
record is persisted in the database regardless of channel.

**Escalation payload includes**:
- Discovery assignment ID
- Company name and stage at escalation
- Reason code (see escalation-notification.json contract)
- Evidence summary (what was found and what is missing)
- Required human action (confirm/override/provide-information/close)
- Confidence score if below threshold

**Workflow behaviour on escalation**: The n8n workflow pauses at the escalating stage.
Execution resumes only after a human response is received (via webhook callback) or
the assignment is marked closed by the Sales Manager.

**Alternatives considered**:

| Alternative | Why Rejected |
|-------------|-------------|
| Hard-code email as escalation channel | Inflexible; different TechNova clients use different communication tools |
| Fire-and-forget notification (no workflow pause) | BDS-001 could proceed with uncertain data; violates the Critical Thinking principle |
| Store escalation in database and let Sales Manager pull | Creates latency in time-sensitive escalations; active push is more reliable |

---

## Decision 5: Duplicate Detection

**Unknown**: How does BDS-001 detect and eliminate duplicate companies across sessions?

**Decision**: Two-pass duplicate detection using company domain (exact match) as the primary
key and company name fuzzy matching (token sort ratio ≥85%) as the secondary check.

**Pass 1 — Domain match**: Extract company domain from any URL found (e.g., acme.com).
Query episodic memory for exact domain match. If found, flag as duplicate.

**Pass 2 — Name fuzzy match**: Normalise company name (lowercase, strip legal suffixes:
Ltd, LLC, Inc, Corp). Compute token sort ratio against all companies in episodic memory
within the same industry. If ≥85%, flag as potential duplicate and surface for human
confirmation rather than auto-reject (cross-region same-named companies are valid).

**Alternatives considered**:

| Alternative | Why Rejected |
|-------------|-------------|
| Exact company name match only | Misses "Acme Ltd" vs "Acme Limited"; too many false negatives |
| AI-based entity resolution (Claude comparison) | Expensive at scale; suitable as v2 enhancement when duplicate rate is known |

---

## Decision 6: Report Output Format

**Unknown**: What format does the Business Discovery Report take and how is it delivered?

**Decision**: Business Discovery Report is produced as a structured JSON object (persisted
in the database) and simultaneously rendered as a Markdown document for human consumption.
Both representations are stored; the Markdown version is delivered to the Sales Manager.

**Report sections** (maps to 8 Definition-of-Success questions):
1. Company Overview (what it does)
2. Business Operations (how it operates)
3. Decision Makers (who decides)
4. Workflow Analysis (where work repeats)
5. Bottleneck Analysis (what slows them down)
6. AI Opportunity Analysis (where AI creates value)
7. Recommended Digital Employee (which + why)
8. ROI Estimate (expected business value)
9. Confidence Scores (per section)
10. Evidence Index (source citations)

**Alternatives considered**:

| Alternative | Why Rejected |
|-------------|-------------|
| PDF report generation | Harder to version, update, or integrate into downstream CRM tools |
| Plain text only | No structured data for analytics or future ML improvement |
| Direct CRM write | Out of scope per FR-024; BDS-001 MUST NOT modify CRM records |

---

## Decision 7: Digital Employee Library Management

**Unknown**: Where does the catalogue of available Digital Employees live and how does
BDS-001 access it?

**Decision**: The Digital Employee Library is stored as a structured JSON catalogue in
PostgreSQL (the `digital_employee_library` table) and is part of BDS-001's long-term
memory. TechNova's AI Architecture Team is responsible for maintaining and updating this
catalogue. It is loaded into BDS-001's semantic memory at startup and refreshed on a
configurable schedule (default: daily).

**Catalogue entry per Digital Employee**:
- ID, name, description
- Business problems it solves
- Industries it is suited for
- Capabilities (list of business capabilities)
- Evidence required to recommend it
- Expected ROI category

**Alternatives considered**:

| Alternative | Why Rejected |
|-------------|-------------|
| Hardcode library in system prompt | Cannot be updated without redeploying the agent; difficult to audit |
| External API call per recommendation | Latency overhead per stage; the library is small enough to cache |

---

## All Unknowns Resolved

No NEEDS CLARIFICATION markers remain. All decisions are documented above with rationale
and rejected alternatives. Plan.md Phase 1 design may proceed.
