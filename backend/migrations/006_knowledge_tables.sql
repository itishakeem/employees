-- Migration 006: Knowledge tables — digital_employee_library and industry_knowledge

DO $$ BEGIN
    CREATE TYPE roi_category AS ENUM ('high', 'medium', 'low', 'variable');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

CREATE TABLE IF NOT EXISTS digital_employee_library (
    id                          TEXT PRIMARY KEY,   -- human-readable slug e.g. "de-receptionist"
    name                        TEXT NOT NULL,
    description                 TEXT NOT NULL,
    business_problems_solved    TEXT[] NOT NULL DEFAULT '{}',
    suited_industries           TEXT[] NOT NULL DEFAULT '{}',
    capabilities                TEXT[] NOT NULL DEFAULT '{}',
    evidence_required           TEXT[] NOT NULL DEFAULT '{}',
    expected_roi_category       roi_category NOT NULL DEFAULT 'variable',
    updated_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_del_suited_industries
    ON digital_employee_library USING GIN (suited_industries);
CREATE INDEX IF NOT EXISTS idx_del_capabilities
    ON digital_employee_library USING GIN (capabilities);

CREATE TABLE IF NOT EXISTS industry_knowledge (
    id                          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    industry_name               TEXT NOT NULL UNIQUE,
    common_roles                TEXT[] NOT NULL DEFAULT '{}',
    typical_bottlenecks         TEXT[] NOT NULL DEFAULT '{}',
    common_tech_stack           TEXT[] NOT NULL DEFAULT '{}',
    regulatory_context          TEXT,
    research_tips               TEXT[],
    updated_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_industry_knowledge_name
    ON industry_knowledge (industry_name);
