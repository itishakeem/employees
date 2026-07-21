-- Migration 010: Persist research_plan for resume + add JSONB/Markdown to reports

-- Allow the orchestrator to resume after a server restart by storing the
-- Claude-generated research plan alongside the assignment record.
ALTER TABLE research_assignments
    ADD COLUMN IF NOT EXISTS research_plan JSONB;

-- The _persist_report function needs JSONB + Markdown storage that the original
-- schema was missing. The normalized FK columns stay as-is.
ALTER TABLE business_discovery_reports
    ADD COLUMN IF NOT EXISTS report_data      JSONB,
    ADD COLUMN IF NOT EXISTS markdown_content TEXT;
