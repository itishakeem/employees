-- Migration 003: Research tables — business_profiles and decision_maker_profiles

DO $$ BEGIN
    CREATE TYPE growth_stage AS ENUM ('startup', 'growth', 'established', 'enterprise');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE role_category AS ENUM (
        'founder', 'ceo', 'owner', 'director',
        'operations_manager', 'department_manager', 'other'
    );
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

-- sources[] stored as JSONB array of SourceCitation objects
CREATE TABLE IF NOT EXISTS business_profiles (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    qualified_company_id    UUID NOT NULL REFERENCES qualified_companies(id),
    assignment_id           UUID NOT NULL REFERENCES research_assignments(id),
    products_services       TEXT[] NOT NULL,
    revenue_model           TEXT NOT NULL,
    customer_segments       TEXT[] NOT NULL,
    company_size_estimate   TEXT NOT NULL,
    growth_stage            growth_stage NOT NULL,
    digital_presence_summary TEXT NOT NULL,
    sources                 JSONB NOT NULL DEFAULT '[]'::JSONB,
    confidence_score        NUMERIC(4,3) NOT NULL CHECK (confidence_score >= 0 AND confidence_score <= 1),
    information_age_flag    BOOLEAN NOT NULL DEFAULT FALSE,
    researched_at           TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT bp_sources_not_empty CHECK (jsonb_array_length(sources) >= 1)
);

CREATE INDEX IF NOT EXISTS idx_business_profiles_company
    ON business_profiles (qualified_company_id);

CREATE TABLE IF NOT EXISTS decision_maker_profiles (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    qualified_company_id    UUID NOT NULL REFERENCES qualified_companies(id),
    assignment_id           UUID NOT NULL REFERENCES research_assignments(id),
    full_name               TEXT NOT NULL,
    role                    TEXT NOT NULL,
    role_category           role_category NOT NULL,
    linkedin_url            TEXT,
    public_contact_info     TEXT,
    source_url              TEXT NOT NULL,
    confidence_score        NUMERIC(4,3) NOT NULL CHECK (confidence_score >= 0 AND confidence_score <= 1),
    identified_at           TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_decision_maker_profiles_company
    ON decision_maker_profiles (qualified_company_id);
