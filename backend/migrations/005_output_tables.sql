-- Migration 005: Output tables — business_discovery_reports, weekly_summaries, escalation_records

DO $$ BEGIN
    CREATE TYPE completion_status AS ENUM ('complete', 'rework_required', 'needs_validation');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE escalation_reason_code AS ENUM (
        'conflicting_evidence',
        'decision_maker_not_found',
        'high_value_enterprise_opportunity',
        'legal_compliance_uncertainty',
        'confidence_below_threshold',
        'information_unverifiable',
        'strategy_requires_human_judgment',
        'no_public_information_available'
    );
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE required_action AS ENUM ('confirm', 'override', 'provide_information', 'close');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

CREATE TABLE IF NOT EXISTS business_discovery_reports (
    id                              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    assignment_id                   UUID NOT NULL REFERENCES research_assignments(id),
    qualified_company_id            UUID NOT NULL REFERENCES qualified_companies(id),
    business_profile_id             UUID NOT NULL REFERENCES business_profiles(id),
    decision_maker_profile_ids      UUID[] NOT NULL DEFAULT '{}',
    bottleneck_ids                  UUID[] NOT NULL DEFAULT '{}',
    opportunity_ids                 UUID[] NOT NULL DEFAULT '{}',
    roi_estimate_ids                UUID[] NOT NULL DEFAULT '{}',
    executive_summary               TEXT NOT NULL,
    answers_definition_of_success   BOOLEAN NOT NULL DEFAULT FALSE,
    personalized_outreach_insights  TEXT NOT NULL,
    completion_status               completion_status NOT NULL DEFAULT 'needs_validation',
    overall_confidence_score        NUMERIC(4,3) NOT NULL CHECK (overall_confidence_score >= 0 AND overall_confidence_score <= 1),
    no_opportunity_rationale        TEXT,
    delivered_at                    TIMESTAMPTZ,
    created_at                      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_bdr_assignment
    ON business_discovery_reports (assignment_id);
CREATE INDEX IF NOT EXISTS idx_bdr_company
    ON business_discovery_reports (qualified_company_id);

-- Enforce the FK from qualified_companies.prior_discovery_id now that bdr table exists
ALTER TABLE qualified_companies
    ADD CONSTRAINT fk_prior_discovery
    FOREIGN KEY (prior_discovery_id) REFERENCES business_discovery_reports(id);

CREATE TABLE IF NOT EXISTS weekly_summaries (
    id                          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    week_start                  DATE NOT NULL,
    week_end                    DATE NOT NULL,
    companies_researched        INTEGER NOT NULL CHECK (companies_researched >= 0),
    reports_completed           INTEGER NOT NULL CHECK (reports_completed >= 0),
    reports_failed              INTEGER NOT NULL CHECK (reports_failed >= 0),
    escalations_filed           INTEGER NOT NULL CHECK (escalations_filed >= 0),
    industries_covered          TEXT[] NOT NULL DEFAULT '{}',
    top_bottleneck_categories   TEXT[] NOT NULL DEFAULT '{}',
    methodology_improvements    TEXT[] NOT NULL,
    icp_quality_assessment      TEXT NOT NULL,
    generated_at                TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT weekly_summary_date_order CHECK (week_start <= week_end),
    CONSTRAINT weekly_methodology_required CHECK (array_length(methodology_improvements, 1) >= 1)
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_weekly_summaries_week
    ON weekly_summaries (week_start, week_end);

CREATE TABLE IF NOT EXISTS escalation_records (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    assignment_id           UUID NOT NULL REFERENCES research_assignments(id),
    stage_at_escalation     TEXT NOT NULL,
    reason_code             escalation_reason_code NOT NULL,
    evidence_summary        TEXT NOT NULL,
    required_action         required_action NOT NULL,
    confidence_score        NUMERIC(4,3) CHECK (confidence_score >= 0 AND confidence_score <= 1),
    notified_at             TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    resolved_at             TIMESTAMPTZ,
    resolution              TEXT,
    resolved_by             TEXT
);

CREATE INDEX IF NOT EXISTS idx_escalation_records_assignment
    ON escalation_records (assignment_id);
CREATE INDEX IF NOT EXISTS idx_escalation_records_unresolved
    ON escalation_records (resolved_at)
    WHERE resolved_at IS NULL;
