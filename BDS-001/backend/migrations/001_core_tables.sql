-- Migration 001: Core tables — research_assignments and icp_definitions

-- Enums for ResearchAssignment
DO $$ BEGIN
    CREATE TYPE assignment_stage AS ENUM (
        'pending', 'planning', 'discovery', 'qualification',
        'research', 'decision_makers', 'analysis', 'bottlenecks',
        'opportunities', 'roi', 'reporting', 'complete', 'escalated', 'closed'
    );
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE assignment_status AS ENUM (
        'in_progress', 'needs_validation', 'complete', 'rework_required'
    );
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

CREATE TABLE IF NOT EXISTS icp_definitions (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    version             INTEGER NOT NULL CHECK (version >= 1),
    name                TEXT NOT NULL,
    target_industries   TEXT[] NOT NULL,
    target_regions      TEXT[] NOT NULL,
    size_range_min      INTEGER,
    size_range_max      INTEGER,
    business_model_types TEXT[],
    exclusion_rules     TEXT[],
    custom_rules        TEXT[],
    created_by          TEXT NOT NULL,
    effective_from      DATE NOT NULL,
    superseded_at       DATE,
    CONSTRAINT icp_size_range_check CHECK (
        size_range_min IS NULL OR size_range_max IS NULL OR size_range_min <= size_range_max
    )
);

CREATE INDEX IF NOT EXISTS idx_icp_definitions_active
    ON icp_definitions (superseded_at)
    WHERE superseded_at IS NULL;

CREATE TABLE IF NOT EXISTS research_assignments (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    target_industry     TEXT NOT NULL,
    geographic_region   TEXT NOT NULL,
    company_size_min    INTEGER,
    company_size_max    INTEGER,
    icp_id              UUID NOT NULL REFERENCES icp_definitions(id),
    research_objective  TEXT NOT NULL,
    stage               assignment_stage NOT NULL DEFAULT 'pending',
    status              assignment_status NOT NULL DEFAULT 'in_progress',
    assigned_to         TEXT NOT NULL DEFAULT 'BDS-001',
    sales_manager_id    TEXT NOT NULL,
    completed_at        TIMESTAMPTZ,
    CONSTRAINT assignment_size_range_check CHECK (
        company_size_min IS NULL OR company_size_max IS NULL OR company_size_min <= company_size_max
    )
);

CREATE INDEX IF NOT EXISTS idx_research_assignments_sales_manager
    ON research_assignments (sales_manager_id);
CREATE INDEX IF NOT EXISTS idx_research_assignments_stage
    ON research_assignments (stage);
CREATE INDEX IF NOT EXISTS idx_research_assignments_status
    ON research_assignments (status);
