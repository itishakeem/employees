-- SDR-002: CRM activity records
-- Migration: 013_crm_records.sql

CREATE TABLE IF NOT EXISTS crm_activity_records (
    id                       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    campaign_id              UUID NOT NULL UNIQUE REFERENCES outreach_campaigns(id) ON DELETE CASCADE,
    company_name             TEXT NOT NULL,
    decision_maker_name      TEXT,
    decision_maker_role      TEXT,
    channels_used            TEXT[] NOT NULL DEFAULT '{}',
    message_types_generated  TEXT[] NOT NULL DEFAULT '{}',
    outreach_summary         TEXT NOT NULL,
    approval_status          TEXT NOT NULL,
    send_status              TEXT NOT NULL DEFAULT 'pending'
                                 CHECK (send_status IN ('pending','sent','partially_sent')),
    response_status          TEXT
                                 CHECK (response_status IN ('replied_positive','replied_negative',
                                                            'no_reply') OR response_status IS NULL),
    meeting_booked           BOOLEAN NOT NULL DEFAULT false,
    created_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at               TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Fast lookup by campaign (implicit via UNIQUE, but explicit for clarity)
CREATE INDEX IF NOT EXISTS idx_crm_records_campaign
    ON crm_activity_records (campaign_id);

-- SDR dashboard: recent campaigns by company for CRM view
CREATE INDEX IF NOT EXISTS idx_crm_records_company_date
    ON crm_activity_records (company_name, created_at DESC);

-- Auto-update updated_at
CREATE OR REPLACE FUNCTION update_crm_activity_records_updated_at()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_crm_activity_records_updated_at ON crm_activity_records;
CREATE TRIGGER trg_crm_activity_records_updated_at
    BEFORE UPDATE ON crm_activity_records
    FOR EACH ROW EXECUTE FUNCTION update_crm_activity_records_updated_at();
