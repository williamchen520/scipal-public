-- B7 trace store schema (run inside database scipal_trace).
-- Owner: scipal. Writer/reader roles are granted separately (no passwords here).

CREATE TABLE IF NOT EXISTS trace_events (
  event_id        text NOT NULL,
  trace_id        text NOT NULL,
  span_id         text NOT NULL,
  parent_span_id  text,
  task_id         text,
  run_id           text,
  service          text NOT NULL,
  name             text NOT NULL,
  kind             text NOT NULL CHECK (kind IN ('http','tool','service','task')),
  status           text NOT NULL CHECK (status IN ('ok','error','cancelled')),
  started_at       timestamptz NOT NULL,
  duration_ms      integer,
  attributes       jsonb NOT NULL DEFAULT '{}'::jsonb,
  created_at       timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (event_id, started_at)
) PARTITION BY RANGE (started_at);

CREATE TABLE IF NOT EXISTS trace_events_2026_11
  PARTITION OF trace_events
  FOR VALUES FROM ('2026-11-01') TO ('2026-12-01');

CREATE TABLE IF NOT EXISTS trace_events_default
  PARTITION OF trace_events DEFAULT;

CREATE INDEX IF NOT EXISTS trace_events_trace_idx
  ON trace_events (trace_id, started_at);
CREATE INDEX IF NOT EXISTS trace_events_task_idx
  ON trace_events (task_id, started_at);
CREATE INDEX IF NOT EXISTS trace_events_run_idx
  ON trace_events (run_id, started_at);
CREATE INDEX IF NOT EXISTS trace_events_started_idx
  ON trace_events (started_at);
