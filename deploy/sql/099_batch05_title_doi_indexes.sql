-- BATCH-05: case-insensitive DOI/title matching indexes.
-- # sql_guard: allow-file (CREATE INDEX only)

CREATE INDEX IF NOT EXISTS papers_lower_doi_idx
  ON public.papers (lower(doi));
CREATE INDEX IF NOT EXISTS papers_lower_title_idx
  ON public.papers (lower(title));
