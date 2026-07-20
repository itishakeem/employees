-- Migration 002: Company tables — qualified_companies
-- Note: CandidateCompany is session-scoped in n8n Data Store; no PostgreSQL table needed.

DO $$ BEGIN
    CREATE TYPE operational_status AS ENUM ('active', 'dormant', 'uncertain');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

CREATE TABLE IF NOT EXISTS qualified_companies (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    assignment_id           UUID NOT NULL REFERENCES research_assignments(id),
    candidate_id            UUID NOT NULL,   -- n8n Data Store session ID (no FK)
    company_name            TEXT NOT NULL,
    company_domain          TEXT NOT NULL,
    industry                TEXT NOT NULL,
    geographic_region       TEXT NOT NULL,
    legitimacy_verified     BOOLEAN NOT NULL DEFAULT FALSE,
    operational_status      operational_status NOT NULL DEFAULT 'uncertain',
    priority_score          NUMERIC(4,3) NOT NULL CHECK (priority_score >= 0 AND priority_score <= 1),
    qualified_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    previously_researched   BOOLEAN NOT NULL DEFAULT FALSE,
    prior_discovery_id      UUID    -- FK → business_discovery_reports.id (added in migration 005)
);

CREATE INDEX IF NOT EXISTS idx_qualified_companies_assignment
    ON qualified_companies (assignment_id);
CREATE INDEX IF NOT EXISTS idx_qualified_companies_domain
    ON qualified_companies (company_domain);
CREATE UNIQUE INDEX IF NOT EXISTS idx_qualified_companies_domain_assignment
    ON qualified_companies (company_domain, assignment_id);
