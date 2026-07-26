# ADR-006: SDR-002 Inbox Reply Handling Strategy

- **Status:** Proposed
- **Date:** 2026-07-22
- **Feature:** SDR-002 — Outreach Pipeline

- **Context:** SDR-002 currently operates send-only: it generates cold outreach emails and delivers them via Gmail OAuth2. When a prospect replies, that reply sits in the Gmail inbox with no automated handling. The team wants SDR-002 to detect these replies, generate contextual AI responses, and continue the conversation — closing the loop on the outreach pipeline. Three questions drive this decision: (1) how to detect replies, (2) how to generate the response, and (3) what level of human oversight to apply before the reply is sent.

## Decision

**Cluster: SDR Reply Detection + AI Drafting + Approval Gate**

- **Reply Detection:** Scheduled polling via APScheduler (existing scheduler already in `api/scheduler/`) calling `gmail.users().threads().list()` filtered to the `INBOX` label and matched against stored Gmail `thread_id` values from sent campaigns. Poll interval: every 5 minutes.
- **Thread ID persistence:** Store the Gmail `threadId` returned by the send API in a new `gmail_thread_id` column on `crm_activity_records` at send time. This is the anchor for matching replies to campaigns.
- **AI Draft Generation:** Pass the prospect's reply text + the original cold email body + company context (from `qualified_companies` / `business_profiles`) to the SDR model (`SDRClaudeClient`) to generate a contextual reply draft.
- **Approval Gate:** Store the draft in a new `inbound_replies` table with status `pending_reply`. Surface it in the existing Outreach approval UI (same pattern as campaign approval). A human approves or edits before send.
- **Reply Delivery:** Send via the existing `gmail_client.py`, passing the stored `thread_id` so the reply lands in the same Gmail thread as the original outreach.

## Consequences

### Positive

- Closes the outreach loop — SDR-002 becomes a two-way conversational agent, not just a sender.
- Reuses existing infrastructure: APScheduler, `gmail_client.py`, approval router, and UI pattern — minimal new surface area.
- Human-in-the-loop gate prevents AI hallucinations from reaching prospects without review, matching the existing campaign approval trust model.
- Thread-based reply keeps the conversation in a single Gmail thread, improving deliverability and prospect context.
- Polling is simple to implement and debug vs webhook infrastructure.

### Negative

- 5-minute polling delay means replies aren't handled in real-time; acceptable for outreach cadences but not for real-time chat.
- Polling makes N Gmail API calls every 5 minutes regardless of inbox activity; at low volume this is fine, but could hit Gmail API rate limits at scale (1 billion units/day quota is generous for current usage).
- Storing `gmail_thread_id` requires a DB migration on `crm_activity_records`.
- A new `inbound_replies` table adds schema complexity.
- If a prospect sends multiple replies before approval, all will be queued — needs deduplication logic.

## Alternatives Considered

**Alternative A: Gmail Push Notifications via Google Pub/Sub**
- How: Register a Cloud Pub/Sub topic, call `gmail.users().watch()` to push new message notifications in near-real-time.
- Why rejected: Requires a publicly accessible HTTPS endpoint, GCP Pub/Sub setup, and ongoing watch renewal (expires every 7 days). Significant operational overhead for the current single-server deployment. Can be adopted later when scale demands real-time handling.

**Alternative B: Fully Autonomous Reply (No Approval Gate)**
- How: SDR-002 detects reply → generates response → sends immediately without human review.
- Why rejected: Acceptable for high-volume, low-stakes campaigns but too risky for B2B enterprise outreach where one bad AI reply can damage a relationship. The current trust model requires human sign-off on all outbound messages. This can be relaxed per-campaign in a future iteration.

**Alternative C: Manual Reply Only (No Automation)**
- How: Operator checks Gmail manually and replies themselves.
- Why rejected: Defeats the purpose of a digital SDR employee. The Gmail OAuth2 integration and existing AI pipeline already make automation straightforward.

**Alternative D: Forward Replies to Operator Email for Manual Handling**
- How: Use a Gmail filter to auto-forward replies to the operator's personal inbox.
- Why rejected: Breaks the audit trail in TechNova OS; no record of replies or response quality in the platform.

## References

- Feature Spec: `SDR-002/specs/001-sdr/spec.md`
- Implementation Plan: `SDR-002/specs/001-sdr/plan.md`
- Related ADRs: none
- Existing Gmail implementation: `SDR-002/backend/sdr/tools/gmail_client.py`
- Existing approval pattern: `SDR-002/backend/sdr_api/routers/approvals.py`
- Evaluator Evidence: `history/prompts/SDR-002/001-gmail-oauth2-email-delivery.green.prompt.md`
