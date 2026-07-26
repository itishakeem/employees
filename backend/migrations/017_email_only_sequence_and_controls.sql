-- Migration 017: Email-only sequence + per-message send tracking + campaign controls.
--
-- SDR-002 redesign: campaigns generate only 3 emails (cold + 2 follow-ups),
-- each email sends independently on approval / schedule, and campaigns gain
-- pause/resume + hard-delete controls.

-- Per-message send tracking (cold email sends on approval; follow-ups on schedule).
ALTER TABLE outreach_messages
    ADD COLUMN IF NOT EXISTS send_status TEXT NOT NULL DEFAULT 'not_sent'
        CHECK (send_status IN ('not_sent', 'sent')),
    ADD COLUMN IF NOT EXISTS sent_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS gmail_message_id TEXT;

-- Campaign pause flag + expanded lifecycle states.
ALTER TABLE outreach_campaigns
    ADD COLUMN IF NOT EXISTS paused BOOLEAN NOT NULL DEFAULT false;

ALTER TABLE outreach_campaigns DROP CONSTRAINT IF EXISTS outreach_campaigns_status_check;
ALTER TABLE outreach_campaigns ADD CONSTRAINT outreach_campaigns_status_check
    CHECK (status IN ('draft', 'generating', 'pending_approval', 'ready_to_send',
                      'active', 'completed', 'escalated', 'rejected'));

-- Index for the follow-up scheduler: find active, non-paused campaigns fast.
CREATE INDEX IF NOT EXISTS idx_outreach_campaigns_active_sched
    ON outreach_campaigns (status, paused)
    WHERE status = 'active';
