# Multi-language Sandbox (C5)

The existing Docker sandbox now has language-specific runner commands:

```text
python    python -m unittest -v <module>
r         Rscript -e "testthat::test_dir('<dir>')"
nextflow  nf-test test <target>
```

## Isolation

```text
no network
read-only workspace
artifact mount rw
resource limits
non-root user
```

## Multi-version matrix

```python
from scripts.code_sandbox import run_sandbox_matrix

result = run_sandbox_matrix(
    proposal, images=["python:3.12", "python:3.13"],
    test_module="test_proposal", timeout=60,
)
```

Each result binds:

```text
image / image_id
proposal_sha256
artifacts_sha256
language / runner
test_module
```

## Signed attestation

The sandbox worker signs each result; `language` and `runner` are included in
the canonical payload when present. Existing results without them keep the
old canonical form.

## Boundaries

```text
R/Nextflow runners require their respective images and tools
sandbox still runs proposed code only under explicit worker invocation
no host execution or network fallback
```
