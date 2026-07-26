-- SDR-002 offer knowledge store
-- Populated by sdr/tools/load_offer_library.py from config/offer-library.json
-- Used by sdr/memory/semantic.py for offer matching during stage_02_extract

CREATE TABLE IF NOT EXISTS sdr_knowledge (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    category    VARCHAR(64)  NOT NULL DEFAULT 'offer',
    name        VARCHAR(255) NOT NULL,
    description TEXT,
    keywords    TEXT[]       NOT NULL DEFAULT '{}',
    updated_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS sdr_knowledge_category_name
    ON sdr_knowledge (category, name);
