CREATE TABLE IF NOT EXISTS agent_tasks (
  task_id text PRIMARY KEY,
  run_id text NOT NULL,
  mode text NOT NULL CHECK (mode IN ('research','engineering')),
  type text NOT NULL,
  status text NOT NULL DEFAULT 'queued'
    CHECK (status IN ('queued','running','waiting_human','completed','failed','cancelled')),
  input_json jsonb NOT NULL DEFAULT '{}'::jsonb,
  result_json jsonb,
  error_code text,
  error_message text,
  idempotency_key text UNIQUE,
  created_by text NOT NULL DEFAULT 'local',
  claimed_by text,
  lease_until timestamptz,
  attempts integer NOT NULL DEFAULT 0,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS agent_tasks_status_created_idx ON agent_tasks (status, created_at);
CREATE INDEX IF NOT EXISTS agent_tasks_lease_idx ON agent_tasks (lease_until);
