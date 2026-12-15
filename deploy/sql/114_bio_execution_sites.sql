# sql_guard: allow-file
-- B1: execution sites and site-bound data assets.

CREATE TABLE IF NOT EXISTS public.execution_sites (
    workspace_id          text NOT NULL DEFAULT 'ws_default',
    site_id               text NOT NULL,
    kind                  text NOT NULL CHECK (kind IN ('workstation','edge_lab','instrument_pc','server','hpc')),
    trust_zone            text NOT NULL DEFAULT 'local'
        CHECK (trust_zone IN ('local','lab','hospital','institutional','cloud')),
    runner_kind           text NOT NULL CHECK (runner_kind IN ('local','nextflow','slurm','tes','instrument')),
    status                text NOT NULL DEFAULT 'online'
        CHECK (status IN ('enrolling','online','degraded','offline','disabled')),
    capabilities          jsonb NOT NULL DEFAULT '{}'::jsonb,
    data_mounts           jsonb NOT NULL DEFAULT '[]'::jsonb,
    allowed_data_classes  jsonb NOT NULL DEFAULT '["public"]'::jsonb,
    allowed_tool_ids      jsonb NOT NULL DEFAULT '[]'::jsonb,
    egress_policy         text NOT NULL DEFAULT 'artifact_only'
        CHECK (egress_policy IN ('raw_never','artifact_only','public_only','allow_by_policy')),
    last_heartbeat_at     timestamptz,
    created_by            text NOT NULL DEFAULT '',
    created_at            timestamptz NOT NULL DEFAULT now(),
    updated_at            timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, site_id)
);

CREATE TABLE IF NOT EXISTS public.data_assets (
    workspace_id          text NOT NULL DEFAULT 'ws_default',
    data_asset_id         text NOT NULL,
    site_id               text NOT NULL,
    path                  text NOT NULL,
    uri                   text NOT NULL DEFAULT '',
    sha256                text NOT NULL DEFAULT '',
    size_bytes            bigint NOT NULL DEFAULT 0,
    data_class            text NOT NULL CHECK (data_class IN ('raw','mixed','public')),
    assay                 text NOT NULL DEFAULT '',
    organism              text NOT NULL DEFAULT '',
    governance            jsonb NOT NULL DEFAULT '{}'::jsonb,
    sample_metadata       jsonb NOT NULL DEFAULT '{}'::jsonb,
    provenance            jsonb NOT NULL DEFAULT '{}'::jsonb,
    lineage               jsonb NOT NULL DEFAULT '{}'::jsonb,
    status                text NOT NULL DEFAULT 'available'
        CHECK (status IN ('available','quarantined','retired')),
    created_by            text NOT NULL DEFAULT '',
    created_at            timestamptz NOT NULL DEFAULT now(),
    updated_at            timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, data_asset_id),
    CONSTRAINT data_assets_site_fk
        FOREIGN KEY (workspace_id, site_id)
        REFERENCES public.execution_sites (workspace_id, site_id)
        ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_data_assets_site
    ON public.data_assets(workspace_id, site_id, status);

GRANT SELECT, INSERT, UPDATE, DELETE ON public.execution_sites TO scipal_core_app;
GRANT SELECT ON public.execution_sites TO scipal_core_reader;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.data_assets TO scipal_core_app;
GRANT SELECT ON public.data_assets TO scipal_core_reader;
