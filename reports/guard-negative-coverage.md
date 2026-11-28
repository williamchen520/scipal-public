# Guard negative coverage

`tests/test_arch_guard_rules.py` covers the executor kinds with deliberate
violations:

```text
deadline_scan       -> expired TODO
forbid_pattern      -> sqlite3.connect
forbid_import       -> forbidden module
forbid_import       -> forbidden symbol
```

| rule id | kind | negative test |
| --- | --- | --- |
| route-unique-owner | route_unique_blueprint | automated: fake Flask URL map with two owners |
| deadline-todo | deadline_scan | automated |
| new-file-no-sqlite | forbid_pattern | automated |
| review-no-storage | forbid_import | automated |
| qa-no-evidence-extractor | forbid_import | automated |
| downloader-no-llm | forbid_import | automated |
| search-no-review-generator | forbid_import | automated |
| no-direct-data-db | forbid_import | automated |

All 8 rule ids now have at least one automated negative case. The route test
injects a fake `api_server.app` URL map, so it stays fast and does not boot the
real application.
