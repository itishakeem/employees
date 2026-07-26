-- Migration 004: Analysis tables — bottlenecks, digital_employee_opportunities, roi_estimates

DO $$ BEGIN
    CREATE TYPE bottleneck_category AS ENUM (
        'manual_data_entry', 'repetitive_admin', 'communication_delay',
        'slow_approval', 'data_duplication', 'customer_response',
        'sales_inefficiency', 'other'
    );
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE severity_level AS ENUM ('high', 'medium', 'low');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE priority_level AS ENUM ('high', 'medium', 'low');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

-- evidence[] stored as JSONB; CHECK enforces at least 1 element (application layer also guards)
CREATE TABLE IF NOT EXISTS bottlenecks (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    qualified_company_id    UUID NOT NULL REFERENCES qualified_companies(id),
    assignment_id           UUID NOT NULL REFERENCES research_assignments(id),
    description             TEXT NOT NULL,
    bottleneck_category     bottleneck_category NOT NULL,
    business_impact         TEXT NOT NULL,
    evidence                JSONB NOT NULL DEFAULT '[]'::JSONB,
    severity                severity_level NOT NULL,
    confidence_score        NUMERIC(4,3) NOT NULL CHECK (confidence_score >= 0 AND confidence_score <= 1),
    identified_at           TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT bottleneck_evidence_required CHECK (jsonb_array_length(evidence) >= 1)
);

CREATE INDEX IF NOT EXISTS idx_bottlenecks_company
    ON bottlenecks (qualified_company_id);
CREATE INDEX IF NOT EXISTS idx_bottlenecks_assignment
    ON bottlenecks (assignment_id);
CREATE INDEX IF NOT EXISTS idx_bottlenecks_category
    ON bottlenecks (bottleneck_category);

CREATE TABLE IF NOT EXISTS digital_employee_opportunities (
    id                          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    bottleneck_id               UUID NOT NULL REFERENCES bottlenecks(id),
    qualified_company_id        UUID NOT NULL REFERENCES qualified_companies(id),
    assignment_id               UUID NOT NULL REFERENCES research_assignments(id),
    recommended_capability      TEXT NOT NULL,
    digital_employee_id         TEXT NOT NULL,
    digital_employee_name       TEXT NOT NULL,
    value_dimensions            TEXT[] NOT NULL,
    expected_business_outcome   TEXT NOT NULL,
    priority                    priority_level NOT NULL,
    confidence_score            NUMERIC(4,3) NOT NULL CHECK (confidence_score >= 0 AND confidence_score <= 1),
    identified_at               TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_de_opportunities_bottleneck
    ON digital_employee_opportunities (bottleneck_id);
CREATE INDEX IF NOT EXISTS idx_de_opportunities_assignment
    ON digital_employee_opportunities (assignment_id);

-- At least one description field must be populated; assumptions must be non-empty
CREATE TABLE IF NOT EXISTS roi_estimates (
    id                              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    opportunity_id                  UUID NOT NULL REFERENCES digital_employee_opportunities(id),
    assignment_id                   UUID NOT NULL REFERENCES research_assignments(id),
    time_saved_description          TEXT,
    cost_reduction_description      TEXT,
    efficiency_gain_description     TEXT,
    revenue_opportunity_description TEXT,
    assumptions                     TEXT[] NOT NULL,
    confidence_score                NUMERIC(4,3) NOT NULL CHECK (confidence_score >= 0 AND confidence_score <= 1),
    estimated_at                    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT roi_assumptions_required CHECK (array_length(assumptions, 1) >= 1),
    CONSTRAINT roi_at_least_one_description CHECK (
        time_saved_description IS NOT NULL OR
        cost_reduction_description IS NOT NULL OR
        efficiency_gain_description IS NOT NULL OR
        revenue_opportunity_description IS NOT NULL
    )
);

CREATE INDEX IF NOT EXISTS idx_roi_estimates_opportunity
    ON roi_estimates (opportunity_id);
