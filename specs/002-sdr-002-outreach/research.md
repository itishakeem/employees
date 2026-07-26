# Phase 0 Research: SDR-002 Sales Development Representative

**Branch**: `002-sdr-002-outreach` | **Date**: 2026-07-21
**Status**: Complete — all unknowns resolved

---

## 1. AI Generation Engine

**Decision**: Claude API — `claude-sonnet-4-6`

**Rationale**: BDS-001 already uses `claude-sonnet-4-6` as its reasoning engine. Reusing
the same model and client library eliminates a new vendor dependency, keeps the API key
footprint minimal, and allows both employees to share the same timeout and retry
configuration in `config.py`. Sonnet 4.6 is the currently deployed model for TechNova OS
and has demonstrated reliable structured JSON output across all BDS-001 stages.

**Alternatives considered**:
- GPT-4o: Would introduce a second LLM vendor, API key, and cost model — rejected.
- Claude Haiku 4.5: Lower cost but reduced quality for nuanced personalized writing — rejected.
  Outreach quality has direct revenue impact; this is not the place to optimize for token cost.
- Template-based generation (no LLM): Rejected. Fixed templates cannot satisfy the
  Personalization is Mandatory principle (§VII). Every prospect needs genuinely unique messaging.

---

## 2. Prompt Strategy: One Prompt Per Message Type

**Decision**: Separate, specialized Claude calls for each message type (cold email,
LinkedIn connection, LinkedIn follow-up, email sequence, call notes, CRM record) — 6 calls
per campaign in total.

**Rationale**: Bundling all message types into a single LLM call reduces quality for each
individual message because the model must manage competing constraints simultaneously.
Separate prompts allow each message to be optimized for its specific channel, length, and
tone constraints. The additional latency (6 sequential calls vs 1) is acceptable within
the 5-minute SLA at Sonnet 4.6 speeds (estimated 25–40 seconds total generation time).

**Alternatives considered**:
- Single bundled prompt: Generates all outputs in one call. Lower latency, but quality
  degrades for later outputs in the bundle. LinkedIn and email have fundamentally different
  tone and length requirements that conflict in a shared context window — rejected.
- Two-pass (context then messages): Extract context in pass 1, generate all in pass 2.
  Reduces calls to 2 but reintroduces bundling problem — rejected.

---

## 3. Minimum Confidence Threshold Default

**Decision**: Default threshold = **65** (out of 100), configurable per campaign.

**Rationale**: BDS-001 uses 0.6 (60%) as its research escalation threshold. SDR-002's
outreach confidence threshold is set slightly higher (65) because:
1. A low-quality outreach message is delivered directly to a prospect — the consequence
   of poor quality is brand damage to TechNova, not just an internal missed insight.
2. The 4-factor outreach confidence score penalizes missing decision maker identity
   (15 pts) and weak offer match (25 pts) — both of which make personalized outreach
   impossible regardless of BDR quality.

An operator can lower this threshold per campaign if they judge the BDR sufficient.
The default of 65 is conservative enough to protect quality while allowing most
well-formed BDRs to proceed.

**Alternatives considered**:
- 0.7 (70): Too restrictive; would escalate campaigns with partial but usable BDRs — rejected.
- Same as BDS-001 (0.6): Ignores the higher consequence of outreach-level quality failures — rejected.
- No threshold (always generate): Violates Evidence-Only Outreach principle (§IX) — rejected.

---

## 4. Outreach Confidence Scoring Model

**Decision**: 4-factor weighted score (0–100):

| Factor | Weight | Inputs |
|---|---|---|
| BDR Quality | 30 pts | BDR confidence score (from BDS-001) + field completeness % |
| Personalization Depth | 30 pts | Count of personalization elements available in PersonalizationContext |
| Offer Match | 25 pts | Cosine similarity between identified AI opportunity and TechNova Offer Library entries |
| Decision Maker Clarity | 15 pts | Name confirmed + role confirmed + contact channel available |

**Score ≥ 65**: Proceed to generation.
**Score < 65**: Escalate with breakdown by factor (so operator knows exactly what is missing).

**Rationale**: The 4 factors directly map to the failure modes identified in FR-006
(escalation triggers). Weighting BDR Quality and Personalization Depth highest reflects
the spec's emphasis on evidence-based personalization. Decision Maker Clarity is weighted
lowest because email can still proceed (to a role-based address) if the individual name
is unknown, with reduced personalization quality.

**Alternatives considered**:
- Binary pass/fail (no scoring): Provides no actionable information to the operator about
  what to improve in the BDR — rejected.
- BDS-001 5-factor model: Designed for research confidence; does not apply to outreach
  quality dimensions — rejected.

---

## 5. Content Validation: Two-Layer Approach

**Decision**: Structural validation + Prohibited-phrase content check (both post-generation, pre-persistence).

**Layer 1 — Structural**: Checks that each message type contains all required fields
(e.g., cold email must have `opening`, `observation`, `bottleneck`, `ai_opportunity`,
`outcome`, `cta`, `closing`). Implemented as a pydantic model validation on the Claude
JSON output.

**Layer 2 — Content**: Regex-based prohibited phrase list applied to the rendered message
body. Prohibited patterns include: "just checking in", "following up on my previous",
"hope this finds you well", "I'm reaching out because", "as I mentioned", ROI guarantees
("guaranteed", "will increase revenue by"), exaggerated claims ("best", "world-class",
"revolutionary").

If Layer 1 fails → regenerate with error context injected into prompt (max 2 retries).
If Layer 2 fails → return message to generation stage with specific violation noted.

**Rationale**: Structural validation catches LLM output drift (missing fields under load
or unusual context). Content validation enforces Principles VII, X, and XII from the
constitution without requiring a second LLM call per message.

**Alternatives considered**:
- LLM self-review pass: A second Claude call to review each message for quality.
  More thorough but doubles cost and latency — deferred to a future version.
- No post-generation validation: Relies on prompt quality alone. Insufficient for
  production; one bad prompt response breaks the entire campaign — rejected.

---

## 6. Human Approval Interface

**Decision**: New pages in the existing TechNova OS Next.js dashboard.
- `/outreach` — campaign list (mirrors `/assignments` page pattern)
- `/outreach/[id]` — campaign detail with per-message approval actions
- `/outreach/[id]/sequence` — sequence timeline and follow-up schedule editor

**Rationale**: The existing TechNova OS dashboard already provides the auth shell, routing
pattern, WebSocket client, and shadcn/ui component library. Building approval UI in the
same framework avoids a second frontend application, a second deployment, and a divergent
design system. The four approval actions (Approve / Edit / Reject / Regenerate) map cleanly
to REST endpoints on the existing FastAPI backend.

**Alternatives considered**:
- Separate approval microservice: Overkill for Version 1; introduces new deployment
  surface — rejected.
- Email-based approval: Requires email integration not currently in TechNova OS — rejected.

---

## 7. CRM Record Format

**Decision**: JSON structured output only (Version 1). The `crm_activity_records` table
stores the structured record. Delivery to an external CRM is out of scope for Version 1.

**Rationale**: The spec explicitly states CRM integration is the responsibility of a
future CRM Employee. SDR-002's contract is to produce the record in a well-defined schema;
the delivery mechanism is not yet determined. A clean JSON output contract enables any
future CRM Employee to consume it without changing SDR-002.

**Alternatives considered**:
- Direct HubSpot/Salesforce integration: Would bind SDR-002 to a specific CRM vendor;
  out of scope per the spec's dependency list — rejected.

---

## 8. Duplicate Outreach Detection

**Decision**: Check `outreach_campaigns` table for the same `bdr_report_id` +
`decision_maker_id` combination within a 90-day rolling window. If a prior campaign
exists and is not in `rejected` status, flag for operator review before creating a new
campaign.

**Rationale**: Sending duplicate outreach to the same contact within a short window is
explicitly listed as an edge case in the spec. A 90-day window reflects typical B2B
outreach cadences (most campaigns complete within 60 days). The operator can override by
explicitly confirming a new campaign against the same contact.

---

## 9. Follow-up Distinctiveness Enforcement

**Decision**: The sequence generator (Stage 6) receives prior messages (cold email + all
generated follow-ups so far) as structured context. Its prompt requires the model to output
a mandatory `new_value_point` field before generating the follow-up body. If `new_value_point`
is empty or repeats a prior point, the structural validator rejects the output and
triggers a regeneration with the explicit instruction to identify a different angle.

**Rationale**: "Just checking in" messages fail Principle X (Value-Driven Follow-up).
Making value distinctiveness a required structured output field enforces this at the
schema level rather than relying on natural language instruction alone.
