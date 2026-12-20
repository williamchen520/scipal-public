# PackageProfile v0

`code_rag.package_profile.build_package_profile()` extracts deterministic
package-level facts without calling an LLM.

```python
from code_rag.package_profile import build_package_profile

profile = build_package_profile(
    ".", language="auto", snapshot_id="snap_demo", commit="abc123",
)
payload = profile.to_dict()
```

## Fields

```text
package_name / version / language
snapshot_id / commit
entrypoints
public_api
dependencies
environment
tests
manifests
license
sbom
profile_digest
```

## Supported ecosystems in v0

```text
Python
  pyproject.toml, setup.cfg, requirements*.txt
  package __init__.py exports

R
  DESCRIPTION, NAMESPACE
  R functions fallback when NAMESPACE has no exports

Nextflow
  nextflow.config manifest
  process / workflow units from .nf files
```

## Boundaries

```text
no LLM call
no network
no database write
no full source in the profile
profile_digest binds snapshot, commit, manifests and extracted facts
```
