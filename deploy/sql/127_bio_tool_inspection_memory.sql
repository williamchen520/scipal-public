# sql_guard: allow-file
-- M2: ToolInspector episodic memory, failure feedback and candidate skills.

CREATE TABLE IF NOT EXISTS public.bio_tool_inspection_episodes (
    workspace_id                text NOT NULL DEFAULT 'ws_default',
    episode_id                  text NOT NULL,
    tool_id                     text NOT NULL,
    tool_version                text NOT NULL,
    code_digest                 text NOT NULL DEFAULT '',
    dependency_hash             text NOT NULL DEFAULT '',
    status                      text NOT NULL DEFAULT 'draft_pending_review'
        CHECK (status IN ('draft_pending_review','reviewed','rejected','stale','superseded')),
    draft_json                  jsonb NOT NULL DEFAULT '{}'::jsonb,
    failure_cause               text NOT NULL DEFAULT ''
        CHECK (failure_cause IN ('','extraction_miss','doc_conflict','criticality_misjudged','version_drift','evidence_missing','validation_failure','incident_recurrence','other')),
    failure_detail              text NOT NULL DEFAULT '',
    feedback_evidence_refs_json jsonb NOT NULL DEFAULT '[]'::jsonb,
    reviewed_by                 text NOT NULL DEFAULT '',
    reviewed_at                 timestamptz,
    created_by                  text NOT NULL DEFAULT '',
    created_at                  timestamptz NOT NULL DEFAULT now(),
    updated_at                  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, episode_id)
);

CREATE INDEX IF NOT EXISTS idx_bio_tool_inspection_episodes_tool
    ON public.bio_tool_inspection_episodes (workspace_id, tool_id, tool_version, status);
CREATE INDEX IF NOT EXISTS idx_bio_tool_inspection_episodes_dependency
    ON public.bio_tool_inspection_episodes (workspace_id, tool_id, tool_version, dependency_hash);

CREATE TABLE IF NOT EXISTS public.bio_tool_inspection_skills (
    workspace_id              text NOT NULL DEFAULT 'ws_default',
    skill_id                  text NOT NULL,
    version                   integer NOT NULL DEFAULT 1 CHECK (version > 0),
    tool_id                   text NOT NULL,
    tool_version              text NOT NULL DEFAULT '',
    skill_kind                text NOT NULL,
    rule_json                 jsonb NOT NULL DEFAULT '{}'::jsonb,
    source_episode_ids_json   jsonb NOT NULL DEFAULT '[]'::jsonb,
    evidence_refs_json        jsonb NOT NULL DEFAULT '[]'::jsonb,
    status                    text NOT NULL DEFAULT 'candidate'
        CHECK (status IN ('candidate','approved','rejected','superseded')),
    proposed_by               text NOT NULL DEFAULT '',
    reviewed_by               text NOT NULL DEFAULT '',
    reviewed_at               timestamptz,
    approved_by               text NOT NULL DEFAULT '',
    approved_at               timestamptz,
    review_reason             text NOT NULL DEFAULT '',
    created_at                timestamptz NOT NULL DEFAULT now(),
    updated_at                timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, skill_id, version)
);

CREATE INDEX IF NOT EXISTS idx_bio_tool_inspection_skills_scope
    ON public.bio_tool_inspection_skills (workspace_id, tool_id, tool_version, status);

GRANT SELECT, INSERT, UPDATE, DELETE ON public.bio_tool_inspection_episodes TO scipal_core_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.bio_tool_inspection_skills TO scipal_core_app;
