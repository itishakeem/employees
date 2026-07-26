-- SDR-002: Outreach messages and approval decisions
-- Migration: 012_outreach_messages.sql

CREATE TABLE IF NOT EXISTS outreach_messages (
    id                       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    campaign_id              UUID NOT NULL REFERENCES outreach_campaigns(id) ON DELETE CASCADE,
    message_type             TEXT NOT NULL
                                 CHECK (message_type IN ('cold_email','linkedin_connection',
                                                         'linkedin_followup','email_followup_1',
                                                         'email_followup_2','email_breakup',
                                                         'call_notes')),
    channel                  TEXT NOT NULL
                                 CHECK (channel IN ('email','linkedin','contact_form')),
    sequence_position        INTEGER,
    content                  JSONB NOT NULL DEFAULT '{}',
    rendered_body            TEXT NOT NULL DEFAULT '',
    approval_status          TEXT NOT NULL DEFAULT 'pending'
                                 CHECK (approval_status IN ('pending','approved','edited','rejected')),
    outreach_confidence_score INTEGER CHECK (outreach_confidence_score BETWEEN 0 AND 100),
    generation_attempts      INTEGER NOT NULL DEFAULT 1,
    created_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at               TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS approval_decisions (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    message_id      UUID NOT NULL REFERENCES outreach_messages(id) ON DELETE CASCADE,
    decision        TEXT NOT NULL
                        CHECK (decision IN ('approved','edited','rejected','regenerated')),
    edited_content  JSONB,
    decided_by      UUID NOT NULL REFERENCES users(id),
    decided_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    notes           TEXT
);

-- Primary lookup: all messages for a campaign, by type
CREATE INDEX IF NOT EXISTS idx_outreach_messages_campaign_type
    ON outreach_messages (campaign_id, message_type);

-- Approval status rollup: find pending messages in a campaign
CREATE INDEX IF NOT EXISTS idx_outreach_messages_approval_status
    ON outreach_messages (campaign_id, approval_status);

-- Approval decisions per message
CREATE INDEX IF NOT EXISTS idx_approval_decisions_message
    ON approval_decisions (message_id, decided_at DESC);

-- Auto-update updated_at
CREATE OR REPLACE FUNCTION update_outreach_messages_updated_at()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_outreach_messages_updated_at ON outreach_messages;
CREATE TRIGGER trg_outreach_messages_updated_at
    BEFORE UPDATE ON outreach_messages
    FOR EACH ROW EXECUTE FUNCTION update_outreach_messages_updated_at();
