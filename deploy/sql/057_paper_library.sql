BEGIN;

INSERT INTO public.libraries
    (library_id, owner_user_id, workspace_id, kind, name, visibility, status, module_id, config)
VALUES
    ('lib_papers', 'system', 'ws_default', 'literature', 'Paper library',
     'workspace', 'ready', 'papers', '{}'::jsonb)
ON CONFLICT (library_id) DO NOTHING;

COMMIT;
