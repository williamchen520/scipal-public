# sql_guard: allow-file
﻿-- P2: record who uploaded a paper so restricted PDFs can be owner-scoped.
ALTER TABLE public.papers
    ADD COLUMN IF NOT EXISTS uploaded_by text;
