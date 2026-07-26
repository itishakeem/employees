-- SDR-002: Outreach campaigns and sequences
-- Migration: 011_outreach_campaigns.sql

CREATE TABLE IF NOT EXISTS outreach_campaigns (
    id                       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    bdr_report_id            UUID NOT NULL REFERENCES business_discovery_reports(id),
    company_id               UUID NOT NULL REFERENCES qualified_companies(id),
    decision_maker_id        UUID REFERENCES decision_maker_profiles(id),
    campaign_settings        JSONB NOT NULL DEFAULT '{}',
    status                   TEXT NOT NULL DEFAULT 'draft'
                                 CHECK (status IN ('draft','generating','pending_approval',
                                                   'ready_to_send','escalated','rejected')),
    outreach_confidence_score INTEGER CHECK (outreach_confidence_score BETWEEN 0 AND 100),
    escalation_reason        TEXT,
    created_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by               UUID REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS outreach_sequences (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    campaign_id   UUID NOT NULL UNIQUE REFERENCES outreach_campaigns(id) ON DELETE CASCADE,
    schedule      JSONB NOT NULL DEFAULT '[]',
    current_step  INTEGER NOT NULL DEFAULT 0,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Duplicate-detection index: find prior campaigns for same report + contact within window
CREATE INDEX IF NOT EXISTS idx_outreach_campaigns_dedup
    ON outreach_campaigns (bdr_report_id, decision_maker_id, created_at DESC);

-- Status query index
CREATE INDEX IF NOT EXISTS idx_outreach_campaigns_status
    ON outreach_campaigns (status, created_at DESC);

-- Auto-update updated_at on row change
CREATE OR REPLACE FUNCTION update_outreach_campaigns_updated_at()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_outreach_campaigns_updated_at ON outreach_campaigns;
CREATE TRIGGER trg_outreach_campaigns_updated_at
    BEFORE UPDATE ON outreach_campaigns
    FOR EACH ROW EXECUTE FUNCTION update_outreach_campaigns_updated_at();
