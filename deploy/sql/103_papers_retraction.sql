# sql_guard: allow-file
-- P3: lifecycle flags. paper_flags remains the evidence table; papers carries
-- the denormalized flag for cheap filtering.
ALTER TABLE public.papers
    ADD COLUMN IF NOT EXISTS retracted boolean NOT NULL DEFAULT false,
    ADD COLUMN IF NOT EXISTS retraction_source text;
