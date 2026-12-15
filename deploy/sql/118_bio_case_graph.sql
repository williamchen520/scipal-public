# sql_guard: allow-file
-- B8: BioCase, TaskGraph/plan hash, run binding, reports, reviews, observations, decision traces.

CREATE TABLE IF NOT EXISTS public.bio_cases (
    workspace_id  text NOT NULL DEFAULT 'ws_default',
    case_id       text NOT NULL,
    title         text NOT NULL DEFAULT '',
    objective     text NOT NULL DEFAULT '',
    assay         text NOT NULL DEFAULT '',
    organism      text NOT NULL DEFAULT '',
    data_class    text NOT NULL DEFAULT 'raw' CHECK (data_class IN ('raw','mixed','public')),
    context_json  jsonb NOT NULL DEFAULT '{}'::jsonb,
    status        text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','active','closed')),
    created_by    text NOT NULL DEFAULT '',
    created_at    timestamptz NOT NULL DEFAULT now(),
    updated_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, case_id)
);

CREATE TABLE IF NOT EXISTS public.bio_task_graphs (
    workspace_id  text NOT NULL DEFAULT 'ws_default',
    task_graph_id text NOT NULL,
    case_id       text NOT NULL,
    version       integer NOT NULL DEFAULT 1,
    plan_hash     text NOT NULL,
    status        text NOT NULL DEFAULT 'awaiting_review'
        CHECK (status IN ('draft','awaiting_review','approved','rejected')),
    graph_json    jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_by    text NOT NULL DEFAULT '',
    approved_by   text NOT NULL DEFAULT '',
    approved_at   timestamptz,
    created_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, task_graph_id),
    CONSTRAINT bio_task_graphs_case_fk
        FOREIGN KEY (workspace_id, case_id)
        REFERENCES public.bio_cases (workspace_id, case_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS public.bio_reports (
    workspace_id  text NOT NULL DEFAULT 'ws_default',
    report_id     text NOT NULL,
    case_id       text NOT NULL,
    revision      integer NOT NULL DEFAULT 1,
    status        text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','reviewed','signed')),
    sections_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    run_ids       jsonb NOT NULL DEFAULT '[]'::jsonb,
    artifact_refs jsonb NOT NULL DEFAULT '[]'::jsonb,
    evidence_refs jsonb NOT NULL DEFAULT '[]'::jsonb,
    human_signoff text NOT NULL DEFAULT '',
    created_by    text NOT NULL DEFAULT '',
    created_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, report_id),
    CONSTRAINT bio_reports_case_fk
        FOREIGN KEY (workspace_id, case_id)
        REFERENCES public.bio_cases (workspace_id, case_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS public.bio_review_records (
    workspace_id  text NOT NULL DEFAULT 'ws_default',
    review_id     text NOT NULL,
    subject_type  text NOT NULL,
    subject_id    text NOT NULL,
    reviewer_type text NOT NULL DEFAULT 'human' CHECK (reviewer_type IN ('human','model')),
    verdict       text NOT NULL CHECK (verdict IN ('supported','refuted','needs_work','inconclusive')),
    evidence_refs jsonb NOT NULL DEFAULT '[]'::jsonb,
    risks         jsonb NOT NULL DEFAULT '[]'::jsonb,
    next_action   text NOT NULL DEFAULT '',
    created_by    text NOT NULL DEFAULT '',
    created_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, review_id)
);

CREATE TABLE IF NOT EXISTS public.bio_decision_traces (
    workspace_id  text NOT NULL DEFAULT 'ws_default',
    trace_id      text NOT NULL,
    case_id       text NOT NULL,
    actor         text NOT NULL DEFAULT '',
    decision_type text NOT NULL DEFAULT '',
    subject_id    text NOT NULL DEFAULT '',
    input_refs    jsonb NOT NULL DEFAULT '[]'::jsonb,
    output_refs   jsonb NOT NULL DEFAULT '[]'::jsonb,
    rationale     text NOT NULL DEFAULT '',
    created_by    text NOT NULL DEFAULT '',
    created_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, trace_id)
);

CREATE TABLE IF NOT EXISTS public.bio_execution_observations (
    workspace_id  text NOT NULL DEFAULT 'ws_default',
    observation_id text NOT NULL,
    run_id        text NOT NULL,
    site_id       text NOT NULL DEFAULT '',
    sequence      integer NOT NULL,
    state         text NOT NULL DEFAULT 'running',
    counts_json   jsonb NOT NULL DEFAULT '{}'::jsonb,
    progress_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    task_attempts_json jsonb NOT NULL DEFAULT '[]'::jsonb,
    observed_at   timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, observation_id),
    UNIQUE (workspace_id, run_id, sequence)
);

ALTER TABLE public.experiment_runs ADD COLUMN IF NOT EXISTS case_id text NOT NULL DEFAULT '';
ALTER TABLE public.experiment_runs ADD COLUMN IF NOT EXISTS task_graph_id text NOT NULL DEFAULT '';
ALTER TABLE public.experiment_runs ADD COLUMN IF NOT EXISTS plan_hash text NOT NULL DEFAULT '';
ALTER TABLE public.experiment_runs ADD COLUMN IF NOT EXISTS run_version integer NOT NULL DEFAULT 1;
ALTER TABLE public.experiment_runs ADD COLUMN IF NOT EXISTS site_id text NOT NULL DEFAULT '';
ALTER TABLE public.experiment_runs ADD COLUMN IF NOT EXISTS data_asset_ids jsonb NOT NULL DEFAULT '[]'::jsonb;
ALTER TABLE public.experiment_runs ADD COLUMN IF NOT EXISTS code_derivation_id text NOT NULL DEFAULT '';
ALTER TABLE public.experiment_runs ADD COLUMN IF NOT EXISTS tool_release_id text NOT NULL DEFAULT '';

GRANT SELECT, INSERT, UPDATE, DELETE ON public.bio_cases TO scipal_core_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.bio_task_graphs TO scipal_core_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.bio_reports TO scipal_core_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.bio_review_records TO scipal_core_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.bio_decision_traces TO scipal_core_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.bio_execution_observations TO scipal_core_app;
