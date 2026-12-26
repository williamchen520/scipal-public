# SQLite Removal Plan

> Date: 2026-12-23  
> Decision: remove SQLite from SciPal, including legacy fallbacks  
> Status: active

## Decision

Scientific state, evidence and execution are PostgreSQL-backed. SQLite is
not a supported alternate runtime and no compatibility fallback is retained.

```text
target: zero sqlite3 imports in production and scripts
target: zero sqlite3.connect call sites
target: no sqlite_script_allowlist exemption
target: no PG<->SQLite compatibility shim
```

## Work plan

| ID | Work item | Output | Acceptance | Priority | Status |
|---|---|---|---|---|---|
| S0 | SQLite inventory + tiered allowlist | tiered `sqlite_script_allowlist.txt` + checker | 35 scripts classified; no unregistered scripts | P0 | DONE |
| S1 | Remove core runtime SQLite fallback | `HybridSearch`, search ingest, review/tenancy legacy paths | no core `sqlite3.connect`; PG required; fail fast | P0 | DONE: services/routes/api server have no sqlite3 imports; tenancy schema moved to test support |
| S2 | Remove SQLite from active scripts | migrate active scripts to PostgreSQL | active scripts no sqlite3 | P0 | DONE: active SQLite scripts removed or migrated |
| S3 | Migrate or archive legacy/backfill scripts | PG rewrite or explicit deletion | only reviewed obsolete scripts remain, then delete | P1 | DONE: all 35 SQLite scripts removed from allowlist |
| S4 | Remove compatibility shim and allowlist | delete SQLite allowlist/guard exceptions | zero sqlite3 imports/calls; gate fails on any new use | P0 | DONE: allowlist empty; pg_sqlite_compat and runtime guard removed |
| S5 | Final verification | full local gate + repo grep | `local_merge_gate.py` pass; zero SQLite runtime references | P0 | IN PROGRESS: runtime/scripts/shims removed; build_db and tests cleanup ongoing |

## S1 core targets

```text
services/search/hybrid_search.py
  remove SQLite/Chroma fallback; require pgvector and fail fast otherwise

services/search/ingest.py
  remove SQLite ingest writer

services/review/*
  remove sqlite3.Connection APIs or move to PG-backed boundary

services/tenancy/*
  remove SQLite-only schema helpers

services/db/pg_sqlite_compat.py
  remove compatibility shim after callers are migrated
```

## S2/S3 script policy

Every allowlisted script gets a tier:

```text
operations       still needed; migrate first
legacy-audit     verify current need; migrate or archive
one-shot-backfill  run if needed, then delete
comparison       migrate to PG or archive
```

No new SQLite script is allowed. A tier is a migration queue, not an exception
for keeping SQLite.

## Hard rule

```text
No "fallback" may silently choose SQLite when PostgreSQL is unavailable.
A missing PostgreSQL configuration must fail with an explicit error.
```

## S0 result

```text
operations:        7
legacy-audit:     15
one-shot-backfill: 13
total:            35
```

## S1.1 HybridSearch fallback removal

```text
services/search/hybrid_search.py
  SCIPAL_VECTOR_BACKEND must be pgvector/pg_vec/postgres
  missing backend raises RuntimeError instead of opening SQLite/Chroma

tests/test_hybrid_pg_fallback.py
  asserts fail-fast behavior
```

## S1.2 ingest SQLite writer removal

```text
services/search/ingest.py
  no sqlite3 import
  no _write_batch_sqlite
  production path requires PostgreSQL

tests/support/ingest_memory_writer.py
  replaces the SQLite test writer with an in-memory writer

tests/support/ingest_sqlite_writer.py
  deleted
```

## S1.3 review/tenancy legacy paths

```text
services/review/*.py
  sqlite3 typing imports removed

services/tenancy/web.py
  removed unused ensure_workspace_scoping helper
  removed sqlite3 import and sqlite_master/PRAGMA scoping SQL

tests: tests.test_principal + tests.test_tenancy: 18 tests, OK
```

## S1.3c trust retraction fallback removal

```text
services/trust/retraction.py
  PG-only flag write/query
  removed SQLite branch and sqlite3 import

scripts/check_retractions.py
  uses PG flag_paper(None, ...)

tests/test_retraction*.py
  PG fake instead of SQLite temp database
```

`scripts/check_retractions.py` is now PG-only and removed from the SQLite script
allowlist. The allowlist now tracks 34 scripts.

### S3 obsolete parity scripts

```text
deleted:
  scripts/schema_parity.py
  scripts/tenancy_mirror_drift.py
  scripts/read_canary_check.py
  scripts/build_claim_balanced_cases.py
  scripts/build_openalex_validation.py
  scripts/build_retriever_queries.py
  scripts/domain_coverage_audit.py
  scripts/openalex_coverage.py
  scripts/hybrid_20_query.py
  scripts/fts_porter_compare.py
  scripts/fts_sentence_compare.py
  scripts/g4_corpus_audit.py
  scripts/hybrid_bias_audit.py
  scripts/retrieval_bias_audit.py
  scripts/sentence_20_query.py
  scripts/soft_cap_mmr_audit.py
  scripts/apply_openalex_domains.py
  scripts/backfill_claim_corpus.py
  scripts/backfill_figure_table_vectors.py
  scripts/backfill_paper_summary_vectors.py
  scripts/backfill_phase0.py
  scripts/build_scifact_pg.py
  scripts/import_abstracts_pg.py
  scripts/repair_abstract_fts.py
  scripts/repair_paragraph_vectors.py
  scripts/fts_shadow_compare.py
  scripts/repair_fts_coverage.py
  scripts/rebuild_chroma.py
  scripts/restore_side_collections.py
  scripts/build_xml_db.py
  build_db/build_xml_db.py
  self_check.py
  scripts/self_check.py
  scripts/backup_sqlite.py
  scripts/verify_backup.py
  scripts/run_backup_loop.py
  deploy/backup.py
  scripts/fts_rerank_shadow.py
  scripts/fts_recall_rerank.py
  scripts/fts_rrf_compare.py
  scripts/profile_rrf_loop.py
  scripts/profile_rerank_query.py
  scripts/profile_rerank_service.py
  scripts/audit_id_vector_contract.py
  database/init_db.py
  build_db/seed_test_data.py

Removed SQLite-specific tests:

```text
tests/test_backup.py
tests/test_backup_policy.py
tests/test_backup_sqlite.py
tests/test_backfill_paper_summary_vectors.py
tests/test_phase0_migration.py
tests/test_repair_fts_coverage.py
tests/test_fts_porter.py
tests/test_repair_abstract_fts.py
tests/test_repair_paragraph_vectors.py
tests/test_fts_rerank_shadow.py
```

## S1.4a unused core imports

```text
services/papers/pg_writes.py
  removed unused sqlite3 import; docstrings now describe PG-only ingest

routes/papers_actions_pdf.py
  removed unused local sqlite3 import
```

## S1.4b HybridSearch residual SQLite removal

```text
services/search/hybrid_search.py
  removed sqlite3 import and self.conn
  removed SQLite FTS fallback
  license attachment is PostgreSQL-only
  removed SQLite chunk/paragraph lookup

tests:
  HybridSearch fallback/license tests use PG fakes
```

## S1.4c remove SQLite runtime guard

```text
deleted services/db/sqlite_guard.py
deleted scripts/sqlite_runtime_audit.py
deleted tests/test_sqlite_guard.py
deleted tests/test_sqlite_runtime_audit.py
removed guard installation from api server and watch runner
```

## S1.4d move tenancy SQLite schema out of production

```text
deleted services/tenancy/schema.py
moved SQLite DDL helper to tests/support/tenancy_sqlite_schema.py
added services/tenancy/roles.py for production ROLES
production tenancy no longer imports sqlite3
```

## S4a remove legacy graph SQLite compatibility adapter

```text
deleted services/search/graph_traverser.py
PGGraphTraverser gained one-hop expand()
UnifiedRetriever uses PGGraphTraverser directly
```

## S4b migrate tree router off pg_sqlite_compat

```text
services/search/tree_router.py
  default conn_factory -> main_read_connection
  queries use PostgreSQL %s placeholders
tests/test_tree_router.py
  uses a PG fake instead of SQLite
```

## S4c migrate tree context off pg_sqlite_compat

```text
services/search/tree_context.py
  default conn_factory -> main_read_connection
  queries use PostgreSQL %s placeholders
tests/support/sqlite_pg_adapter.py
  test-only adapter for the SQLite fixtures
```

## S4d migrate context expander off pg_sqlite_compat

```text
services/search/context_expander.py
  default connection -> main_read_connection
  queries use PostgreSQL %s placeholders
```

## S5 build_db legacy cleanup

```text
deleted 14 unreferenced SQLite build_db scripts:
  analyze_quality.py, audit_structure.py,
  backfill_grobid_mentions.py, backfill_jats_figure_links.py,
  backfill_xml_figures.py, build_domain_profiles.py,
  build_summary_vector_index.py, build_xml_indexes.py,
  extract_captions.py, fix_sections_from_bookmarks.py,
  match_captions_to_figures.py, resolve_ref_dois.py,
  validate_section_tree.py, verify_database.py
```

Second batch:

```text
deleted build_chunks.py, build_citation_index.py,
  build_figure_links.py, build_unified_index.py,
  build_xml_fts.py, pg_v2_import_missing.py
```

Schema fixture move:

```text
moved review/citation_intent/watch/claim_pilot schemas to tests/support
deleted build_claims.py, check_retractions.py, claims_schema.py, trust_schema.py
deleted scripts/seed_claim_pilot.py and tests/test_claims.py
```

```text
deleted build_abstracts_db.py and build_db/build_abstracts_db.py
deleted build_db/generate_postgres_schema.py
removed SQLite sentence-geometry builder from build_db/sentence_geometry.py
```

```text
deleted build_db/build_embeddings.py
deleted build_db/build_paper_graph.py
```

```text
deleted build_db/build_llm_summaries.py
deleted build_db/build_summaries.py
deleted build_db/build_contextual_paragraph_index.py
deleted build_db/build_external_edges.py
deleted their SQLite-only tests
```

```text
deleted build_db/build_fts.py
deleted build_db/build_communities.py
deleted build_db/pg_v2_import_pdf.py
deleted tests/test_papers_fts_triggers.py and test_pdf_v2_contract.py
communities route now reports the legacy builder as removed
```

```text
deleted build_db/build_database.py and its legacy characterization/pipeline tests
removed obsolete build_database schema assertions from scripts/run_tests.sh
```

```text
deleted build_db/backfill_metadata.py
deleted build_db/fix_missing_dois.py
deleted build_db/fix_figure_numbers.py
removed their SQLite-only test cases
```

```text
deleted build_db/dedup_papers.py
deleted build_db/build_sentences.py
deleted build_db/build_sentence_links.py
```

```text
deleted build_db/rebuild_sentence_links.py
deleted build_db/sync_paper_links.py
removed their SQLite structure test cases
```

```text
moved build_db/structure_v2.py SQLite migration helper to tests/support
deleted build_db/build_sections_tree.py and its legacy tests
```

```text
build_db/pg_v2_import_xml.py
  reads paper metadata from PostgreSQL instead of SQLite
  removed --sqlite-db path from CLI
```

```text
build_db/parse_service.py
  parse_running_count uses PGTaskManager.count_running
  removed sqlite3 import
```

```text
build_db/db_writer.py
  PostgreSQL-only writer, supplementary methods use pg_writes
  removed legacy SQLite insert and provenance methods
removed SQLite-only provenance test
```

```text
build_db/import_jats.py
  thin PostgreSQL-only wrapper around import_jats_pg
build_db/structure_v3.py
  deleted legacy SQLite schema/index migration
removed SQLite JATS import/structure tests
services/search/ingest.py uses jats_parser.parse_file directly
```

Test-only cleanup batch 1:

```text
tests/test_guard.py, test_workflow_stages.py: removed unused sqlite3 imports
tests/test_contracts.py: removed sqlite3 exception mapping assertion
tests/test_retriever_plugins.py: removed legacy SQLite FTS availability gate
```

Test-only cleanup batch 2:

```text
deleted unused tests/support/structure_v2.py
architecture guard tests use synthetic forbidden_pkg instead of sqlite3
```

reason:
  all only compared the legacy SQLite database with PostgreSQL
  no production callers; the SQLite side is being retired
```

Remaining SQLite scripts:

```text
operations:        3
legacy-audit:      2
one-shot-backfill: 4
total:             9
```
