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
| route-unique-owner | route_unique_blueprint | manual: imports the Flask app; enforced by arch-guard CI |
| deadline-todo | deadline_scan | automated |
| new-file-no-sqlite | forbid_pattern | automated |
| review-no-storage | forbid_import | automated |
| qa-no-evidence-extractor | forbid_import | automated |
| downloader-no-llm | forbid_import | automated |
| search-no-review-generator | forbid_import | automated |
| no-direct-data-db | forbid_import | automated |

`route-unique-owner` is the only manual case because the executor imports
`api_server.app` and enumerates its live URL map; a temp filesystem cannot
reproduce that without booting the app.
