# sql_guard: allow-file
-- P0.22: durable runtime operation, attempt and receipt storage.

CREATE TABLE IF NOT EXISTS public.runtime_operations (
    workspace_id              text NOT NULL DEFAULT 'ws_default',
    operation_id              text NOT NULL,
    task_id                   text NOT NULL DEFAULT '',
    attempt_id                text NOT NULL DEFAULT '',
    tool_release_id           text NOT NULL DEFAULT '',
    effect_class              text NOT NULL
        CHECK (effect_class IN ('read_only','idempotent_write','external_side_effect','irreversible')),
    idempotency_key           text NOT NULL,
    request_hash              text NOT NULL DEFAULT '',
    status                    text NOT NULL DEFAULT 'requested'
        CHECK (status IN ('requested','dispatched','acknowledged','committed','failed',
                          'cancelled','unknown_outcome','needs_reconcile','compensated')),
    external_operation_id     text NOT NULL DEFAULT '',
    receipt_json              jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_by                text NOT NULL DEFAULT '',
    created_at                timestamptz NOT NULL DEFAULT now(),
    updated_at                timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, operation_id)
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_runtime_operations_idempotency
    ON public.runtime_operations (workspace_id, idempotency_key);

CREATE INDEX IF NOT EXISTS idx_runtime_operations_task
    ON public.runtime_operations (workspace_id, task_id, status);

CREATE TABLE IF NOT EXISTS public.runtime_operation_attempts (
    workspace_id              text NOT NULL DEFAULT 'ws_default',
    operation_id              text NOT NULL,
    attempt                   integer NOT NULL,
    status                    text NOT NULL DEFAULT 'requested',
    error_class               text NOT NULL DEFAULT '',
    error_message             text NOT NULL DEFAULT '',
    started_at                timestamptz NOT NULL DEFAULT now(),
    finished_at               timestamptz,
    created_at                timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, operation_id, attempt),
    CONSTRAINT fk_runtime_operation_attempts_operation
        FOREIGN KEY (workspace_id, operation_id)
        REFERENCES public.runtime_operations (workspace_id, operation_id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS public.runtime_receipts (
    workspace_id              text NOT NULL DEFAULT 'ws_default',
    receipt_id                text NOT NULL,
    operation_id              text NOT NULL,
    receipt_json              jsonb NOT NULL DEFAULT '{}'::jsonb,
    receipt_hash              text NOT NULL DEFAULT '',
    external_operation_id     text NOT NULL DEFAULT '',
    created_at                timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, receipt_id),
    CONSTRAINT fk_runtime_receipts_operation
        FOREIGN KEY (workspace_id, operation_id)
        REFERENCES public.runtime_operations (workspace_id, operation_id)
        ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_runtime_receipts_operation
    ON public.runtime_receipts (workspace_id, operation_id);

GRANT SELECT, INSERT, UPDATE, DELETE ON public.runtime_operations TO scipal_core_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.runtime_operation_attempts TO scipal_core_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.runtime_receipts TO scipal_core_app;
