# ADR-002: Layered Memory Architecture

- **Status:** Accepted
- **Date:** 2026-07-18
- **Feature:** BDS-001 — Business Discovery Specialist
- **Context:** BDS-001 requires four semantically distinct types of memory as defined in
  the Digital Employee Blueprint (§26): working memory (current session state), episodic
  memory (past discoveries), long-term memory (organisational knowledge), and semantic
  memory (industry/domain knowledge). Each type has different volatility, query patterns,
  scale, and update frequency. The architecture must choose how to store and retrieve each
  type while satisfying FR-026 through FR-029 (memory and continuous learning requirements)
  and supporting the 1,000+ past discoveries episodic capacity target from the plan.

## Decision

BDS-001 uses a four-layer memory architecture with purpose-fit storage per layer:

- **Working Memory**: Claude API active conversation context (in-session messages + injected
  context). No separate database needed. Cleared automatically when the session ends or
  the report is delivered.

- **Episodic Memory**: n8n Data Store. Stores completed discovery records, recommendation
  history, and the company registry used for duplicate detection. Queried at Stage 2
  (discovery) and Stage 3 (qualification) every session. Updated at Stage 10 on report
  delivery.

- **Long-Term Memory**: PostgreSQL 15. Stores the Digital Employee Library, ICP definitions,
  industry knowledge patterns, and bottleneck taxonomy. Updated weekly via the review workflow
  and when TechNova's AI Architecture Team publishes library updates.

- **Semantic Memory**: PostgreSQL 15 (separate tables from long-term). Stores general
  business terminology, industry operational best practices, and company-type patterns.
  Updated monthly or when a new industry vertical is added.

**Duplicate detection** runs against the episodic layer: domain exact match (Pass 1),
then name fuzzy match ≥85% token sort ratio (Pass 2). Fuzzy matches surface for human
confirmation rather than auto-reject to handle cross-region entities.

## Consequences

### Positive

- Each memory layer can evolve independently. Replacing the episodic store (e.g., migrating
  from n8n Data Store to a dedicated database) does not require touching the long-term
  or semantic layers.
- Volatile session data (working memory) never persists to disk, eliminating an entire
  class of data leakage risk between sessions.
- n8n Data Store is already part of the orchestration stack (no new infrastructure for
  episodic), keeping the deployment simple for v1.0.
- PostgreSQL's full-text search and fuzzy matching functions (pg_trgm) are sufficient for
  the semantic query patterns at v1.0 scale, avoiding a vector database dependency.
- Memory layers map directly to the blueprint's four memory types, making the implementation
  auditable against the business specification.

### Negative

- Two storage backends (n8n Data Store + PostgreSQL) increase operational complexity
  compared to a single database. Engineers must understand both systems.
- The n8n Data Store has limited query capability compared to SQL. If episodic queries
  become more complex over time (e.g., multi-field joins), migration to PostgreSQL will
  be required.
- Working memory lives entirely in the Claude API conversation context, which has a token
  limit. Long discovery sessions with many research notes may approach context limits
  before Stage 10; session compression logic will be needed in v1.1.
- Cross-layer queries (e.g., "has this company type appeared in past discoveries AND does
  TechNova have a Digital Employee for their top bottleneck?") require application-layer
  orchestration rather than a single database join.

## Alternatives Considered

**Alternative A — Single Flat Database (PostgreSQL for all four layers)**
Store all memory types in one PostgreSQL database with tables differentiated by `memory_type`
column.

Why rejected: Conflates volatile session data with persistent organisational knowledge.
Session records (working memory rows) would clutter long-term knowledge tables. Harder
to audit what is session state vs. permanent knowledge. Clearing a session would require
careful deletion queries rather than the implicit "end of conversation context" boundary.

**Alternative B — Vector Database for All Memory (Pinecone, Weaviate, or pgvector)**
Use a vector database to store all memory types as embeddings, enabling semantic similarity
search across all past discoveries.

Why rejected: Over-engineered for v1.0. BDS-001's queries are structured (find company by
domain, retrieve Digital Employee by capability tag), not unstructured semantic search.
Vector databases add infrastructure complexity and cost without a demonstrated retrieval
quality benefit at the current scale. Flagged as a v2 enhancement when discovery volume
justifies semantic search across 10,000+ records.

**Alternative C — File-Based Memory (JSON Files on Disk)**
Persist episodic and long-term memory as JSON files in a shared volume, read/written
by the Python memory modules.

Why rejected: No transactional safety — concurrent discoveries running in parallel could
corrupt shared files. No query capability beyond full file reads. No audit trail for
individual record updates. Impractical beyond ~100 discovery records.

## References

- Feature Spec: `specs/001-bds-001-discovery/spec.md` — FR-026, FR-027, FR-028, FR-029
- Implementation Plan: `specs/001-bds-001-discovery/plan.md` — §Memory Architecture
- Research: `specs/001-bds-001-discovery/research.md` — §Decision 3: Memory Architecture
- Data Model: `specs/001-bds-001-discovery/data-model.md` — Entity relationships
- Related ADRs: ADR-001 (Business First — each memory layer maps to a business function)
