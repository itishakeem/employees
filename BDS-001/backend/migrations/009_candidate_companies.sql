-- Migration 009: Candidate companies table (replaces n8n Data Store dependency)
-- Previously stored in n8n episodic session store; migrated to PostgreSQL
-- after n8n was removed from the active runtime (ADR-004).

CREATE TABLE IF NOT EXISTS candidate_companies (
    id                   UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    assignment_id        UUID        NOT NULL,
    company_name         TEXT        NOT NULL,
    company_domain       TEXT        NOT NULL DEFAULT '',
    source_url           TEXT        NOT NULL DEFAULT '',
    source_title         TEXT        NOT NULL DEFAULT '',
    qualification_status TEXT        NOT NULL DEFAULT 'pending',
    rejection_reason     TEXT,
    duplicate_of_id      UUID,
    priority_score       DOUBLE PRECISION,
    discovered_at        TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_cc_assignment ON candidate_companies (assignment_id);
CREATE INDEX IF NOT EXISTS idx_cc_status     ON candidate_companies (qualification_status);
