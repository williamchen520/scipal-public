-- 6D: PERF-01/02/04/06/07 indexes.
-- # sql_guard: allow-file (CREATE/DROP INDEX only)

DO $$
BEGIN
  IF to_regclass('public.sentence_links') IS NOT NULL THEN
    EXECUTE 'CREATE INDEX IF NOT EXISTS idx_sentence_links_sentence_id ON public.sentence_links (sentence_id)';
  END IF;
  IF to_regclass('public.supplementary_files') IS NOT NULL THEN
    EXECUTE 'CREATE INDEX IF NOT EXISTS idx_supplementary_files_paper ON public.supplementary_files (paper_id)';
  END IF;
  IF to_regclass('claims.claim_card_events') IS NOT NULL THEN
    EXECUTE 'CREATE INDEX IF NOT EXISTS idx_claim_card_events_action ON claims.claim_card_events (action)';
  END IF;
  IF to_regclass('claims.claim_cards') IS NOT NULL THEN
    EXECUTE 'CREATE INDEX IF NOT EXISTS idx_claim_cards_updated_at ON claims.claim_cards (updated_at DESC)';
  END IF;
  IF to_regclass('public.import_items') IS NOT NULL THEN
    EXECUTE 'CREATE INDEX IF NOT EXISTS idx_import_items_content_hash ON public.import_items (content_hash)';
  END IF;
  IF to_regclass('public.experiment_access_requests') IS NOT NULL THEN
    EXECUTE 'CREATE INDEX IF NOT EXISTS idx_experiment_access_workspace_owner ON public.experiment_access_requests (workspace_id, owner_user_id)';
  END IF;
  IF to_regclass('public.review_projects') IS NOT NULL THEN
    EXECUTE 'CREATE INDEX IF NOT EXISTS idx_review_projects_owner ON public.review_projects (owner)';
  END IF;
  IF to_regclass('public.review_webhooks') IS NOT NULL THEN
    EXECUTE 'CREATE INDEX IF NOT EXISTS idx_review_webhooks_project ON public.review_webhooks (project_id)';
  END IF;
  IF to_regclass('public.watch_profiles') IS NOT NULL THEN
    EXECUTE 'CREATE INDEX IF NOT EXISTS idx_watch_profiles_owner ON public.watch_profiles (owner)';
  END IF;
END $$;

DROP INDEX IF EXISTS public.idx_sections_paper_id;
DROP INDEX IF EXISTS public.idx_paragraphs_paper_id;
DROP INDEX IF EXISTS public.idx_sentences_paper_id;
DROP INDEX IF EXISTS public.idx_figures_paper_id;
DROP INDEX IF EXISTS public.idx_tables_paper_id;
