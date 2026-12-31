-- NS-07: back up and normalize legacy invalid watch profile config.
--
-- Backup tables keep the full pre-normalization row:
--   public.watch_profile_config_backup
--   lib_ws_default.watch_profile_config_backup
-- Restore with:
--   python scripts/restore_watch_profile_config.py --schema public --apply
--   python scripts/restore_watch_profile_config.py --schema lib_ws_default --apply

CREATE TABLE IF NOT EXISTS public.watch_profile_config_backup (
    profile_id bigint PRIMARY KEY,
    backed_up_at timestamptz NOT NULL DEFAULT now(),
    snapshot jsonb NOT NULL
);

INSERT INTO public.watch_profile_config_backup (profile_id, snapshot)
SELECT wp.id, to_jsonb(wp)
FROM public.watch_profiles wp
WHERE (
    wp.interval_days IS NULL OR wp.interval_days NOT BETWEEN 1 AND 365
    OR wp.window_days IS NULL OR wp.window_days NOT BETWEEN 1 AND 365
    OR wp.top_journal_count IS NULL OR wp.top_journal_count NOT BETWEEN 1 AND 200
    OR wp.max_items IS NULL OR wp.max_items NOT BETWEEN 1 AND 5
    OR wp.same_journal_limit IS NULL OR wp.same_journal_limit NOT BETWEEN 1 AND 5
    OR wp.language IS NULL OR wp.language NOT IN ('zh', 'en')
    OR wp.language <> lower(btrim(wp.language))
    OR wp.delivery IS NULL OR wp.delivery <> 'dsh'
    OR wp.metric_type IS NULL OR wp.metric_type NOT IN ('openalex', 'sjr')
    OR wp.metric_type <> lower(btrim(wp.metric_type))
    OR wp.enabled IS NULL OR wp.enabled NOT IN (0, 1)
    OR (
        wp.metric_min IS NOT NULL
        AND (
            wp.metric_min < 0
            OR wp.metric_min > 1000
            OR wp.metric_min = 'NaN'::double precision
        )
    )
)
AND NOT EXISTS (
    SELECT 1
    FROM public.watch_profile_config_backup b
    WHERE b.profile_id = wp.id
)
ON CONFLICT (profile_id) DO NOTHING;

UPDATE public.watch_profiles
SET interval_days = CASE WHEN interval_days BETWEEN 1 AND 365 THEN interval_days ELSE 3 END,
    window_days = CASE WHEN window_days BETWEEN 1 AND 365 THEN window_days ELSE 7 END,
    top_journal_count = CASE WHEN top_journal_count BETWEEN 1 AND 200 THEN top_journal_count ELSE 30 END,
    max_items = CASE WHEN max_items BETWEEN 1 AND 5 THEN max_items ELSE 3 END,
    same_journal_limit = CASE WHEN same_journal_limit BETWEEN 1 AND 5 THEN same_journal_limit ELSE 2 END,
    language = CASE
        WHEN lower(btrim(coalesce(language, ''))) IN ('zh', 'en')
        THEN lower(btrim(language))
        ELSE 'zh'
    END,
    delivery = 'dsh',
    metric_type = CASE
        WHEN lower(btrim(coalesce(metric_type, ''))) IN ('openalex', 'sjr')
        THEN lower(btrim(metric_type))
        ELSE 'openalex'
    END,
    metric_min = CASE
        WHEN metric_min IS NOT NULL
            AND metric_min >= 0
            AND metric_min <= 1000
            AND metric_min <> 'NaN'::double precision
        THEN metric_min
        ELSE NULL
    END,
    enabled = CASE WHEN enabled IN (0, 1) THEN enabled ELSE 1 END;

-- Tenant-pilot copy (created by 017_p4b2b3_tenant_tasks_watch.sql).
CREATE TABLE IF NOT EXISTS lib_ws_default.watch_profile_config_backup (
    profile_id bigint PRIMARY KEY,
    backed_up_at timestamptz NOT NULL DEFAULT now(),
    snapshot jsonb NOT NULL
);

INSERT INTO lib_ws_default.watch_profile_config_backup (profile_id, snapshot)
SELECT wp.id, to_jsonb(wp)
FROM lib_ws_default.watch_profiles wp
WHERE (
    wp.interval_days IS NULL OR wp.interval_days NOT BETWEEN 1 AND 365
    OR wp.window_days IS NULL OR wp.window_days NOT BETWEEN 1 AND 365
    OR wp.top_journal_count IS NULL OR wp.top_journal_count NOT BETWEEN 1 AND 200
    OR wp.max_items IS NULL OR wp.max_items NOT BETWEEN 1 AND 5
    OR wp.same_journal_limit IS NULL OR wp.same_journal_limit NOT BETWEEN 1 AND 5
    OR wp.language IS NULL OR wp.language NOT IN ('zh', 'en')
    OR wp.language <> lower(btrim(wp.language))
    OR wp.delivery IS NULL OR wp.delivery <> 'dsh'
    OR wp.metric_type IS NULL OR wp.metric_type NOT IN ('openalex', 'sjr')
    OR wp.metric_type <> lower(btrim(wp.metric_type))
    OR wp.enabled IS NULL OR wp.enabled NOT IN (0, 1)
    OR (
        wp.metric_min IS NOT NULL
        AND (
            wp.metric_min < 0
            OR wp.metric_min > 1000
            OR wp.metric_min = 'NaN'::double precision
        )
    )
)
AND NOT EXISTS (
    SELECT 1
    FROM lib_ws_default.watch_profile_config_backup b
    WHERE b.profile_id = wp.id
)
ON CONFLICT (profile_id) DO NOTHING;

UPDATE lib_ws_default.watch_profiles
SET interval_days = CASE WHEN interval_days BETWEEN 1 AND 365 THEN interval_days ELSE 3 END,
    window_days = CASE WHEN window_days BETWEEN 1 AND 365 THEN window_days ELSE 7 END,
    top_journal_count = CASE WHEN top_journal_count BETWEEN 1 AND 200 THEN top_journal_count ELSE 30 END,
    max_items = CASE WHEN max_items BETWEEN 1 AND 5 THEN max_items ELSE 3 END,
    same_journal_limit = CASE WHEN same_journal_limit BETWEEN 1 AND 5 THEN same_journal_limit ELSE 2 END,
    language = CASE
        WHEN lower(btrim(coalesce(language, ''))) IN ('zh', 'en')
        THEN lower(btrim(language))
        ELSE 'zh'
    END,
    delivery = 'dsh',
    metric_type = CASE
        WHEN lower(btrim(coalesce(metric_type, ''))) IN ('openalex', 'sjr')
        THEN lower(btrim(metric_type))
        ELSE 'openalex'
    END,
    metric_min = CASE
        WHEN metric_min IS NOT NULL
            AND metric_min >= 0
            AND metric_min <= 1000
            AND metric_min <> 'NaN'::double precision
        THEN metric_min
        ELSE NULL
    END,
    enabled = CASE WHEN enabled IN (0, 1) THEN enabled ELSE 1 END;
