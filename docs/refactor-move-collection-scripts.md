# Refactor: move root collection scripts into scripts/data_collection

[OVERWRITE_ALLOW]

## Why

Nine data-collection entry scripts were scattered at the repository root.
They are command-line tools, not project-root contract files. Four of them
still wrote SQLite and were obsolete after the PostgreSQL-only migration.

## Impact

Moved:

```text
batch_download_pmc.py
download_bioinformatics_methods.py
download_pmc_xml.py
download_protocols.py
download_pubmed_abstracts.py
  -> scripts/data_collection/
```

Deleted:

```text
batch_parse_new_papers.py
fetch_from_ncbi.py
fetch_metadata.py
import_zotero_metadata.py
```

Updated:

```text
scripts/build_project_release.py
tests/test_contact_identity.py
tests/test_search_log_safety.py
services/search/online_downloader.py
docs/guides/...
docs/architecture/print-baseline.json
```

## Verification

```text
contact/search/print tests: OK
local CI --skip-tests: LOCAL_CI_OK
```
