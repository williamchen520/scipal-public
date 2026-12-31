-- Login rate limiting shared across API workers.
-- scope is 'user' or 'ip'; key_hash is sha256('scope\0normalized-key').

CREATE TABLE IF NOT EXISTS public.login_rate_limits (
    scope text NOT NULL,
    key_hash text NOT NULL,
    window_started timestamptz NOT NULL DEFAULT now(),
    failures integer NOT NULL DEFAULT 0 CHECK (failures >= 0),
    PRIMARY KEY (scope, key_hash)
);

CREATE INDEX IF NOT EXISTS login_rate_limits_window_idx
    ON public.login_rate_limits (window_started);

GRANT SELECT, INSERT, UPDATE, DELETE
    ON public.login_rate_limits TO scipal_core_app;
