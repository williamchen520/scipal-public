# sql_guard: allow-file
﻿-- ETH-01/ETH-02: structured license metadata for papers.
-- No backfill here; ETH-02 parser fills new imports, backfill is a separate run.

ALTER TABLE public.papers
    ADD COLUMN IF NOT EXISTS license text,
    ADD COLUMN IF NOT EXISTS license_source text,
    ADD COLUMN IF NOT EXISTS content_version text;
