# sql_guard: allow-file
-- S2: layered sampling plans/manifests and validation promotion.

CREATE TABLE IF NOT EXISTS public.bio_sampling_plans (
    workspace_id  text NOT NULL DEFAULT 'ws_default',
    sampling_plan_id text NOT NULL,
    case_id       text NOT NULL,
    source_data_asset_id text NOT NULL,
    tier          text NOT NULL DEFAULT 'L1' CHECK (tier IN ('L0','L1','L2','L3')),
    strata_json   jsonb NOT NULL DEFAULT '{}'::jsonb,
    seed          integer NOT NULL DEFAULT 0,
    method        text NOT NULL DEFAULT 'stratified',
    n_min         integer NOT NULL DEFAULT 0,
    fraction      numeric NOT NULL DEFAULT 0,
    sampler_code_digest text NOT NULL DEFAULT '',
    status        text NOT NULL DEFAULT 'active',
    created_by    text NOT NULL DEFAULT '',
    created_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, sampling_plan_id),
    CONSTRAINT bio_sampling_plans_case_fk
        FOREIGN KEY (workspace_id, case_id)
        REFERENCES public.bio_cases (workspace_id, case_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS public.bio_sampling_manifests (
    workspace_id  text NOT NULL DEFAULT 'ws_default',
    sampling_manifest_id text NOT NULL,
    sampling_plan_id text NOT NULL,
    case_id       text NOT NULL,
    source_data_asset_id text NOT NULL,
    tier          text NOT NULL DEFAULT 'L1' CHECK (tier IN ('L0','L1','L2','L3')),
    site_id       text NOT NULL,
    selected_count integer NOT NULL DEFAULT 0,
    selected_ids_hash text NOT NULL DEFAULT '',
    source_hash   text NOT NULL DEFAULT '',
    data_class    text NOT NULL DEFAULT 'raw',
    manifest_artifact_ref text NOT NULL DEFAULT '',
    created_by    text NOT NULL DEFAULT '',
    created_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, sampling_manifest_id),
    CONSTRAINT bio_sampling_manifests_plan_fk
        FOREIGN KEY (workspace_id, sampling_plan_id)
        REFERENCES public.bio_sampling_plans (workspace_id, sampling_plan_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS public.bio_validation_records (
    workspace_id  text NOT NULL DEFAULT 'ws_default',
    validation_id text NOT NULL,
    case_id       text NOT NULL,
    tier          text NOT NULL DEFAULT 'L2' CHECK (tier IN ('L0','L1','L2','L3')),
    run_id        text NOT NULL,
    code_digest   text NOT NULL DEFAULT '',
    plan_hash     text NOT NULL DEFAULT '',
    sampling_manifest_id text NOT NULL DEFAULT '',
    metrics_json  jsonb NOT NULL DEFAULT '{}'::jsonb,
    test_report_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    status        text NOT NULL DEFAULT 'awaiting_approval'
        CHECK (status IN ('awaiting_approval','approved','rejected')),
    approved_by   text NOT NULL DEFAULT '',
    approved_at   timestamptz,
    created_by    text NOT NULL DEFAULT '',
    created_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, validation_id),
    CONSTRAINT bio_validation_records_case_fk
        FOREIGN KEY (workspace_id, case_id)
        REFERENCES public.bio_cases (workspace_id, case_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_bio_sampling_plans_case
    ON public.bio_sampling_plans (workspace_id, case_id);
CREATE INDEX IF NOT EXISTS idx_bio_sampling_manifests_case
    ON public.bio_sampling_manifests (workspace_id, case_id);
CREATE INDEX IF NOT EXISTS idx_bio_validation_records_case
    ON public.bio_validation_records (workspace_id, case_id, tier, status);

ALTER TABLE public.experiment_runs
    ADD COLUMN IF NOT EXISTS code_digest text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS sampling_manifest_id text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS validation_tier text NOT NULL DEFAULT 'L1',
    ADD COLUMN IF NOT EXISTS validation_id text NOT NULL DEFAULT '';

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'experiment_runs_validation_tier_check'
    ) THEN
        ALTER TABLE public.experiment_runs
            ADD CONSTRAINT experiment_runs_validation_tier_check
            CHECK (validation_tier IN ('L0','L1','L2','L3'));
    END IF;
END
$$;

GRANT SELECT, INSERT, UPDATE, DELETE ON public.bio_sampling_plans TO scipal_core_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.bio_sampling_manifests TO scipal_core_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.bio_validation_records TO scipal_core_app;
