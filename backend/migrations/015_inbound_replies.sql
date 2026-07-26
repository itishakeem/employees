-- SDR-002: Inbox reply tracking
-- Migration: 015_inbound_replies.sql

-- Add gmail_thread_id to crm_activity_records so we can match incoming replies
ALTER TABLE crm_activity_records
    ADD COLUMN IF NOT EXISTS gmail_thread_id TEXT;

CREATE INDEX IF NOT EXISTS idx_crm_records_thread_id
    ON crm_activity_records (gmail_thread_id)
    WHERE gmail_thread_id IS NOT NULL;

-- Store inbound replies from prospects with AI-drafted responses
CREATE TABLE IF NOT EXISTS inbound_replies (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    campaign_id      UUID NOT NULL REFERENCES outreach_campaigns(id) ON DELETE CASCADE,
    gmail_thread_id  TEXT NOT NULL,
    gmail_message_id TEXT NOT NULL UNIQUE,   -- prevent duplicate processing of the same message
    prospect_email   TEXT NOT NULL,
    received_at      TIMESTAMPTZ NOT NULL,
    prospect_message TEXT NOT NULL,
    draft_reply      TEXT NOT NULL,
    status           TEXT NOT NULL DEFAULT 'pending_review'
                         CHECK (status IN ('pending_review', 'approved', 'sent', 'dismissed')),
    sent_at          TIMESTAMPTZ,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_inbound_replies_campaign
    ON inbound_replies (campaign_id);

CREATE INDEX IF NOT EXISTS idx_inbound_replies_status
    ON inbound_replies (status, created_at DESC);

CREATE OR REPLACE FUNCTION update_inbound_replies_updated_at()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_inbound_replies_updated_at ON inbound_replies;
CREATE TRIGGER trg_inbound_replies_updated_at
    BEFORE UPDATE ON inbound_replies
    FOR EACH ROW EXECUTE FUNCTION update_inbound_replies_updated_at();
