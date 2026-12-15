# sql_guard: allow-file
-- W6: explicit Research / Regulated mode for BioCase.

ALTER TABLE public.bio_cases
    ADD COLUMN IF NOT EXISTS mode text NOT NULL DEFAULT 'research';

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'bio_cases_mode_check'
    ) THEN
        ALTER TABLE public.bio_cases
            ADD CONSTRAINT bio_cases_mode_check CHECK (mode IN ('research','regulated'));
    END IF;
END
$$;
