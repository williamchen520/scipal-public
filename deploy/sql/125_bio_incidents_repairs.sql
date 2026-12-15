# sql_guard: allow-file
-- K6.5: ExecutionIncident and RepairRecord.

CREATE TABLE IF NOT EXISTS public.bio_execution_incidents (
    workspace_id text NOT NULL DEFAULT 'ws_default',
    incident_id text NOT NULL,
    case_id text NOT NULL DEFAULT '',
    run_id text NOT NULL DEFAULT '',
    step_id text NOT NULL DEFAULT '',
    phase text NOT NULL DEFAULT 'execution',
    error_code text NOT NULL,
    error_class text NOT NULL DEFAULT 'unknown',
    retryable boolean NOT NULL DEFAULT false,
    message text NOT NULL DEFAULT '',
    log_refs_json jsonb NOT NULL DEFAULT '[]'::jsonb,
    artifact_refs_json jsonb NOT NULL DEFAULT '[]'::jsonb,
    tool_release_id text NOT NULL DEFAULT '',
    code_digest text NOT NULL DEFAULT '',
    contract_hash text NOT NULL DEFAULT '',
    plan_hash text NOT NULL DEFAULT '',
    params_hash text NOT NULL DEFAULT '',
    site_id text NOT NULL DEFAULT '',
    scheduler_job_id text NOT NULL DEFAULT '',
    attempt integer NOT NULL DEFAULT 1,
    detected_by text NOT NULL DEFAULT '',
    detected_at timestamptz NOT NULL DEFAULT now(),
    status text NOT NULL DEFAULT 'open'
        CHECK (status IN ('open','triage','repair_proposed','repair_approved','resolved','closed')),
    resolution text NOT NULL DEFAULT '',
    closed_by text NOT NULL DEFAULT '',
    closed_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, incident_id)
);

CREATE TABLE IF NOT EXISTS public.bio_repair_records (
    workspace_id text NOT NULL DEFAULT 'ws_default',
    repair_id text NOT NULL,
    incident_id text NOT NULL,
    repair_type text NOT NULL DEFAULT 'infrastructure_fix'
        CHECK (repair_type IN ('transient_retry','param_fix','code_fix','reference_fix','data_fix','infrastructure_fix')),
    diagnosis text NOT NULL DEFAULT '',
    root_cause text NOT NULL DEFAULT '',
    evidence_refs_json jsonb NOT NULL DEFAULT '[]'::jsonb,
    proposed_by text NOT NULL DEFAULT '',
    proposed_at timestamptz NOT NULL DEFAULT now(),
    patch_ref text NOT NULL DEFAULT '',
    code_derivation_id text NOT NULL DEFAULT '',
    parameter_diff_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    tests_run_json jsonb NOT NULL DEFAULT '[]'::jsonb,
    test_results_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    reviewed_by text NOT NULL DEFAULT '',
    approved_by text NOT NULL DEFAULT '',
    approved_at timestamptz,
    new_tool_release_id text NOT NULL DEFAULT '',
    new_plan_hash text NOT NULL DEFAULT '',
    resume_from_checkpoint text NOT NULL DEFAULT '',
    rerun_run_id text NOT NULL DEFAULT '',
    resolution text NOT NULL DEFAULT '',
    closed_by text NOT NULL DEFAULT '',
    closed_at timestamptz,
    status text NOT NULL DEFAULT 'proposed'
        CHECK (status IN ('proposed','approved','rejected','closed')),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, repair_id),
    CONSTRAINT bio_repair_incident_fk FOREIGN KEY (workspace_id, incident_id)
        REFERENCES public.bio_execution_incidents (workspace_id, incident_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_bio_incidents_run
    ON public.bio_execution_incidents (workspace_id, run_id, status);
CREATE INDEX IF NOT EXISTS idx_bio_repairs_incident
    ON public.bio_repair_records (workspace_id, incident_id, status);

GRANT SELECT, INSERT, UPDATE, DELETE ON public.bio_execution_incidents TO scipal_core_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.bio_repair_records TO scipal_core_app;
