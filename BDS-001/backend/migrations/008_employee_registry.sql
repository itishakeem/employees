-- Migration 008: TechNova OS v1 — Digital Employee registry table.
--
-- One row per registered Digital Employee. The dashboard auto-discovers
-- and displays all rows. Adding a new employee requires only a new row here
-- plus a new src/ runtime module tree (ADR-005).

CREATE TABLE IF NOT EXISTS digital_employees (
    id                      TEXT PRIMARY KEY,       -- e.g. 'bds-001'
    name                    TEXT NOT NULL,
    mission                 TEXT NOT NULL,
    status                  TEXT NOT NULL DEFAULT 'active',   -- active | inactive
    current_assignment_id   UUID REFERENCES research_assignments(id),
    current_stage           TEXT,
    confidence_last_run     FLOAT,
    reports_generated       INTEGER NOT NULL DEFAULT 0,
    responsibilities        TEXT[] NOT NULL DEFAULT '{}'
);

-- Seed BDS-001 as the first registered Digital Employee.
INSERT INTO digital_employees (id, name, mission, status, responsibilities)
VALUES (
    'bds-001',
    'Business Discovery Specialist',
    'To discover, analyze, and understand businesses before TechNova initiates contact, '
    'enabling personalized, consultative, and value-driven sales conversations through '
    'accurate business intelligence.',
    'active',
    ARRAY[
        'Discover target companies matching the current Ideal Customer Profile (ICP).',
        'Research and understand business operations.',
        'Identify decision makers from publicly available information.',
        'Analyze workflows, bottlenecks, and repetitive processes.',
        'Evaluate AI and Digital Employee opportunities.',
        'Estimate ROI for identified opportunities.',
        'Produce Business Discovery Reports.',
        'Maintain discovery memory and contribute to weekly/monthly summaries.'
    ]
)
ON CONFLICT (id) DO NOTHING;
