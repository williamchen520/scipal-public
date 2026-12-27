# Scripts

This directory contains repository automation, gates, generators, workers, and
data-collection entrypoints.

## Main groups

```text
Gates / checks
  local_merge_gate.py, local_ci.py, validate_arch.py,
  check_baselines.py, check_boundaries.py, bio_boundary_guard.py,
  audit_sqlite.py, check_scale_counters.py, release_preflight.py,
  ci_attestation.py, publish_gate_status.py, approve_exception.py

Test execution
  run_tests.py (canonical), run_env_tests.py, select_tests.py,
  test_runner_worker.py, test_observability.py,
  run_tests_guarded.py (stop-loss wrapper)

Generated artifacts
  generate_all.py, export_code_graph.py, export_codemap.py,
  export_code_map.py, export_routes.py, build_project_release.py,
  audit_chain_anchor.py

Data collection
  data_collection/  (NCBI, PMC, protocols, bioinformatics methods)

Bio workers / runners
  run_scanpy_worker.py, run_scanpy_worker.ps1, run_bio_case_execution.py

Review / retrieval utilities
  run_regeneration_worker.py, run_viewpoint_outbox_worker.py,
  capability_guard.py, capability_search.py
```

`data_collection/` is the deliberate home for the former root-level collector
scripts. Other extracted one-off scripts were removed during the module-audit
remediation.
