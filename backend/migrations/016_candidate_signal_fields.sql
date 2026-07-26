-- Migration 016: Add missing candidate signal columns to candidate_companies.
--
-- Stage 2 (discovery) has always produced apparent_industry, apparent_region,
-- size_signal, icp_match_signal, and exclusion_flag per candidate, but
-- migration 009 never added columns for them. The repository silently
-- inserted/selected only the columns that existed, so Stage 3 (qualification)
-- always received blank industry/region signal and rejected nearly every
-- candidate — causing the pipeline to skip stages 4-10 for lack of any
-- qualified companies.

ALTER TABLE candidate_companies
    ADD COLUMN IF NOT EXISTS apparent_industry  TEXT NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS apparent_region     TEXT NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS size_signal         TEXT NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS icp_match_signal    TEXT NOT NULL DEFAULT 'low',
    ADD COLUMN IF NOT EXISTS exclusion_flag      TEXT;
