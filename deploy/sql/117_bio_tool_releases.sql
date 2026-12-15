# sql_guard: allow-file
-- B7: ToolRelease provenance, approval and run admission metadata.

ALTER TABLE public.experiment_tools
    ADD COLUMN IF NOT EXISTS release_status text NOT NULL DEFAULT 'legacy'
        CHECK (release_status IN ('legacy','draft','approved','rejected','retired'));
ALTER TABLE public.experiment_tools
    ADD COLUMN IF NOT EXISTS source_snapshot_id text NOT NULL DEFAULT '';
ALTER TABLE public.experiment_tools
    ADD COLUMN IF NOT EXISTS derivation_id text NOT NULL DEFAULT '';
ALTER TABLE public.experiment_tools
    ADD COLUMN IF NOT EXISTS license text NOT NULL DEFAULT '';
ALTER TABLE public.experiment_tools
    ADD COLUMN IF NOT EXISTS sbom_json jsonb NOT NULL DEFAULT '{}'::jsonb;
ALTER TABLE public.experiment_tools
    ADD COLUMN IF NOT EXISTS test_report_json jsonb NOT NULL DEFAULT '{}'::jsonb;
ALTER TABLE public.experiment_tools
    ADD COLUMN IF NOT EXISTS build_report_json jsonb NOT NULL DEFAULT '{}'::jsonb;
ALTER TABLE public.experiment_tools
    ADD COLUMN IF NOT EXISTS approved_by text NOT NULL DEFAULT '';
ALTER TABLE public.experiment_tools
    ADD COLUMN IF NOT EXISTS approved_at timestamptz;
