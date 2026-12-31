# code-rag module (P1 skeleton)

> Independent `scipal_code` module. No Flask import.

## Current

```text
schema        code_rag v1
service       health
indexing      Python AST + Nextflow block scanner (P2)
search        hybrid code_search (P3)
embeddings    bge-small-zh 512
```

P2 smoke:

```text
scanpy 1.12.5    208 files / 1,819 units / 11,437 edges
nf-core/rnaseq   254 files / 759 units / 143 edges
```

## Schema

```text
code_sources
code_snapshots
code_files
code_units
code_edges
code_embeddings
code_ingest_runs
```

Every row carries `library_id`; code payloads never live in `scipal_core`.

## Migrate

```bash
SCIPAL_CODE_DSN=... python scripts/migrate_code_rag.py
```

## Health

```bash
SCIPAL_CODE_DSN=... python -m code_rag.service health
```

## Embedding

```bash
SCIPAL_CODE_DSN=... python -m code_rag.index --library-id lib_xxx
```

## Resolve calls

```bash
SCIPAL_CODE_DSN=... python -m code_rag.resolve --library-id lib_xxx
```

P2.5 scanpy:

```text
calls 9,127
resolved 1,425 (15.6%)
trace normalize_total -> 4 nodes / 18 edges
```

## HTTP API (UI)

```bash
SCIPAL_CODE_READ_DSN=... python -m code_rag.api --port 5010
```

## C3 context package

```bash
SCIPAL_CODE_READ_DSN=... python -m code_rag.context <unit_id> --library-id lib_xxx
```

Returns target unit + file imports + outbound dependencies (direction=out/in/both).

## H5.1 source snapshot and full-file binding

```bash
SCIPAL_CODE_READ_DSN=... python -m code_rag.full_file snapshot \
  --library-id lib_xxx [--snapshot-id snap_xxx]

SCIPAL_CODE_READ_DSN=... python -m code_rag.full_file file \
  --library-id lib_xxx --path pkg/module.py [--snapshot-id snap_xxx]

SCIPAL_CODE_READ_DSN=... python -m code_rag.full_file unit \
  --library-id lib_xxx --unit-id unit_xxx
```

Python API:

```python
from code_rag.full_file import get_file_for_unit, get_full_file, get_snapshot

snapshot = get_snapshot("lib_xxx", snapshot_id="snap_xxx")
full = get_full_file("lib_xxx", "pkg/module.py", snapshot_id="snap_xxx")
full_from_symbol = get_file_for_unit("lib_xxx", "unit_xxx")
```

HTTP endpoints (same internal token/workspace authorization as other CodeRAG
routes):

```text
GET /libraries/<library_id>/snapshot[?snapshot_id=snap_xxx]
GET /libraries/<library_id>/file?path=pkg/module.py[&snapshot_id=snap_xxx]
GET /libraries/<library_id>/file?unit_id=unit_xxx[&snapshot_id=snap_xxx]
```

Rules:

```text
omitted snapshot_id -> library's active snapshot
explicit snapshot_id -> active or inactive pinned snapshot
full file text only comes from code_units with unit_type='file'
SHA-256 is recomputed from text and must equal code_files.content_hash
missing file unit, ambiguous file units, or hash drift fail explicitly
symbol snippets are never returned as a full file
```

Successful full-file responses include `full_file=true`, `hash_verified=true`,
`snapshot_id`, `source_id`, `commit_sha`, `ref`, `package_version`, `repo_url`,
`file_id`, `unit_id`, `path`, `language`, `content_hash`, and the exact `text`.
`unit` reads also include `requested_unit` for the symbol that was resolved.

## H5.2 edit context

```bash
SCIPAL_CODE_READ_DSN=... python -m code_rag.edit_context \
  --library-id lib_xxx --unit-id unit_xxx [--snapshot-id snap_xxx] \
  [--source-root G:/repos/pkg-1.2.3] [--max-tokens 12000]
```

Python API:

```python
from code_rag.edit_context import build_edit_context

context = build_edit_context(
    "lib_xxx",
    unit_id="unit_xxx",
    source_root="G:/repos/pkg-1.2.3",  # optional
)
```

The builder is deterministic and LLM-free. It returns:

```text
base              snapshot/commit/package/path/content_hash binding
target_file       complete H5.1 file text; never replaced by a snippet
target_unit       requested symbol/unit when unit_id is used
definitions       definitions in the target file
references        incoming/outgoing code_edges (calls, imports, ...)
imports           parsed imports plus import edges
tests             call-edge affected tests and explicit name candidates
package_profile   profile from a pinned source_root when available
configs           bounded manifest/config text from that source_root
entrypoints       package entrypoints from the profile
edit_policy       existing_file_mode=minimal_diff_required
budget/truncation field limits, token estimate and exact trim flags
```

`source_root` may be omitted. The builder then resolves it from
`code_rag/repos.lock.json` only when repo URL and commit match, and verifies
the target file hash and, when available, the Git HEAD. If no matching root
is available, `package_profile.available=false`, `configs=[]` and
`entrypoints=[]`; the full-file and structural context still work.

Token budget behavior:

```text
target_file is mandatory and never truncated
optional sections are trimmed: configs, profile lists, definitions,
references, tests, imports
field caps are applied before token trimming
target_file_exceeds_budget / within_budget are reported explicitly
```

## H5.3 minimal patch proposal

```bash
SCIPAL_CODE_READ_DSN=... python -m code_rag.patch_proposal proposal.json
```

Python API:

```python
from code_rag.patch_proposal import validate_patch_proposal

result = validate_patch_proposal(proposal)
```

Structured proposal contract:

```json
{
  "proposal_id": "prop_1",
  "task": "change a normalization threshold",
  "summary": "lower the threshold",
  "base": {
    "library_id": "lib_xxx",
    "snapshot_id": "snap_xxx",
    "commit_sha": "abc123",
    "package_version": "1.2.3"
  },
  "changes": [
    {
      "op": "update",
      "path": "pkg/module.py",
      "base_content_hash": "<base sha256 hex>",
      "diff": "--- a/pkg/module.py\n+++ b/pkg/module.py\n@@ ..."
    },
    {
      "op": "add",
      "path": "pkg/new_module.py",
      "content": "def helper():\n    return 1\n"
    }
  ]
}
```

Rules:

```text
base.library_id + base.snapshot_id identify the pinned snapshot
base commit/package fields, when supplied, must match the snapshot
update: only unified diff; base_content_hash must match H5.1 full file
update: full content is rejected
add: only full content; path must not exist in the snapshot
unified diff must have matching headers, hunk counts, new starts and base lines
path traversal, absolute paths, .git and duplicate paths are rejected
the validator applies hunks in memory only; it writes no workspace
```

Successful output is `kind=code_patch_proposal`, `status=proposed`,
`patch_hash=sha256:...`, plus per-change `new_content_hash`/`content_hash`,
hunk statistics and `applied=false`, `workspace_written=false`,
`sandbox_started=false`.

## H5.4 code materialization and RunnableScriptBundle

```bash
SCIPAL_CODE_READ_DSN=... python -m code_rag.materializer \
  --proposal proposal.json \
  --source-root G:/repos/pkg-1.2.3 \
  --workspace-dir G:/work/pkg-candidate \
  --bundle-path G:/work/pkg-candidate.bundle.json
```

Python API:

```python
from code_rag.materializer import CodeMaterializer

materializer = CodeMaterializer(source_root="G:/repos/pkg-1.2.3")
result = materializer.materialize(proposal, "G:/work/pkg-candidate")
workspace_path = result["workspace_path"]
bundle = result["bundle"]
```

Materialization is deterministic and LLM-free. It first calls the H5.3
validator, then verifies the source checkout before copying anything.

```text
source_root is required and must be an existing directory
workspace_dir must not exist and must be outside source_root
git source: HEAD must match base.commit_sha and tracked files must be clean
update: source file text must match the H5.3 base_content_hash
non-git source: update-only materialization is allowed after base hash checks
non-git source: add-only proposals fail closed because the base is unverified
```

Only tracked regular files are copied. Symbolic links are rejected. Gitlinks
for unexpanded submodules are skipped and recorded in
`provenance.skipped_gitlinks`; a proposal targeting a path below a gitlink is
rejected. The materializer applies the validated diff or new-file bytes, then
rehashes every file. Unchanged files must still match the bytes copied from the
source root.

Package facts are rebuilt from the materialized workspace and become:

```text
schema/kind          scipal.runnable_script_bundle.v1 / runnable_script_bundle
bundle_id/hash       deterministic canonical hash; no workspace path inside
proposal/base/patch  H5.3 proposal, pinned snapshot and patch provenance
package              name, version, language, license
entrypoint           selected entrypoint plus all detected entrypoints
run_command/runnable declared command and whether one was found
environment/image    manifests, dependencies, runtime image and digest input
tests                detected or caller-supplied tests, never executed here
files                per-path sha256, size and updated/added/unchanged status
```

The bundle never claims execution or test success:

```text
test_status=not_run
tests_executed=false
execution_verified=false
run_status=not_run
```

The returned `workspace_path` is intentionally outside the bundle, so the same
proposal and source produce the same `bundle_hash` in different workspace
locations. If `bundle_path` is supplied, it must be outside both the workspace
and the source root. H5.5 validates the bundle in a hardened sandbox; H5.6
connects the result to Harness assertions and replay comparison.

## H5.5 sandbox entrypoint and dependency validation

```bash
python -m code_rag.sandbox_validation \
  --bundle G:/work/pkg-candidate.bundle.json \
  --workspace G:/work/pkg-candidate \
  --image scipal-app:latest \
  --timeout 120 \
  --artifact-dir G:/work/pkg-artifacts \
  --json
```

Python API:

```python
from code_rag.sandbox_validation import validate_bundle_in_sandbox

validation = validate_bundle_in_sandbox(
    result["bundle"],
    result["workspace_path"],
    image="scipal-app:latest",
    artifact_dir="G:/work/pkg-artifacts",
)
```

Preflight is fail-closed and happens before any container starts:

```text
bundle schema/kind, bundle_hash and bundle_id must match canonical content
workspace must contain exactly the files listed in the bundle
every path must be relative and safe; symlinks and special files are rejected
every file size and sha256 must match
the image must already exist locally; validation never pulls
explicit image_digest, when present, must match the actual local image id
missing entrypoint or missing tests fail explicitly
artifact_dir must be empty and outside the workspace
```

The sandbox uses the existing hardened Docker boundary:

```text
--network none
--read-only
--tmpfs /tmp:rw,size=64m
--cap-drop ALL
--security-opt no-new-privileges
--user 65534:65534
--memory 512m --cpus 0.5 --pids-limit 128
workspace mounted read-only at /workspace
only explicit non-secret environment values are passed
no host environment, host secrets or Docker socket are mounted
```

Phases and failure semantics:

```text
dependencies   required packages are checked with importlib.metadata (Python)
               or requireNamespace (R); optional pyproject-* extras are skipped
               unless check_optional_dependencies=True
               missing -> dependencies_missing; probe failure -> dependency_probe_failed
entrypoint     run_command is executed as argv, never through a shell
               non-zero -> entrypoint_failed; timeout -> entrypoint_timeout
tests          Python uses unittest -v; zero executed tests fail as
               tests_not_executed; R uses testthat; Nextflow uses nf-test
               failures -> tests_failed; timeout -> tests_timeout
artifacts      collected from /artifacts (50 files / 5 MB bound)
```

H5.4 console-script targets such as `pkg.cli:main` are invoked through the
callable, not merely imported. Dependency checks verify package presence, not
version-constraint solving. The bundle remains immutable: H5.5 returns a
separate `scipal.sandbox_validation.v1` result with `status`, `failures`,
dependency/entrypoint/test phase results, artifact hashes and provenance.
`provenance.entrypoint_executed` and `provenance.tests_executed` distinguish
real execution from a skipped phase. H5.5 does not implement Harness replay or
materialization assertions.

## H5.6 Harness materialization assertions

The JSON printed by H5.4 (`workspace_path` + `bundle`) can be saved as a
Harness materialization fixture:

```python
from services.harness.adapters import MaterializationAdapter
from services.harness.contracts import TrialSpec
from services.harness.materialization import materialization_assertions

assertions = materialization_assertions(
    files=["bio_demo/__init__.py", "bio_demo/cli.py", "tests/test_cli.py"],
    entrypoint="bio_demo.cli:main",
    dependencies=["scanpy"],
    artifacts=["entrypoint.txt"],
    output_contains="ENTRYPOINT_OK",
    output_not_contains="Traceback",
)
trial = TrialSpec(
    "materialization_demo",
    "materialized local patch",
    fixture_ref="G:/work/pkg-materialization.json",
    assertions=assertions,
)
adapter = MaterializationAdapter()
```

The default adapter loads the fixture, calls
`validate_bundle_in_sandbox` from H5.5, and exposes H5.5 results as deterministic
Harness `actual` data. The added assertion kinds are:

```text
materialization_files         exact expected paths + verified workspace hashes
materialization_entrypoint    target, run command, execution status and execution
materialization_dependencies  installed required packages and no missing packages
materialization_execution     sandbox, entrypoint and tests all executed/passed
materialization_artifacts     artifact paths subset/exact of expected output range
output_contains               expected stdout/stderr text by phase or all
output_not_contains           forbidden stdout/stderr text by phase or all
```

Adapter failures retain an explicit stage:

```text
failure_stage=materialization  bundle/hash/workspace/file-set preflight failure
failure_stage=execution        image/dependency/entrypoint/test sandbox failure
failure_stage=""               passed
```

`compare_runs` adds a `materialization` block. Its stable fingerprint covers
bundle id/hash, status/failure stage, dependency presence, entrypoint exit
status, test execution/targets and artifact hashes. Timing, durations and raw
stdout are excluded, so repeated runs of the same bundle remain comparable.

## H5.7 partial-edit goldens

[partial_edit_goldens.json](<../tests/fixtures/code_materialization/partial_edit_goldens.json>)
pins three minimal edits over a real `packaging 26.3` source snapshot:

```text
threshold_glibc_minor       _manylinux.py default 50 -> 51        +1 / -1
parameter_parse_wheel_limit utils.py parse_wheel_filename limit    +3 / -1
function_empty_platform_tags tags.py explicit empty platforms      +3 / -3
```

Every case records the base hash, unified diff, new hash, hunk/line counts,
expected unchanged-file count, added entrypoint/test content and test marker.
The fixture snapshot records all file hashes and a tree hash; each golden
keeps the other 26 snapshot files byte-identical.

Default structural tests run without Docker. The real pipeline is explicitly
env-gated:

```powershell
$env:SCIPAL_H57_GOLDENS = "1"
python -m unittest tests.test_code_materialization_goldens.PartialEditGoldenIntegrationTests -v
```

The integration path verifies H5.3 patch validation, H5.4 materialization,
H5.5 Docker entrypoint/tests, and H5.6 Harness assertions plus replay compare.
The review evidence is in
[the H5.7 audit report](../docs/audits/2026-12-28-h57-partial-edit-goldens.md).

## P1 real bioinformatics goldens (scanpy 1.12.5)

[scanpy_partial_edit_goldens.json](<../tests/fixtures/code_materialization/scanpy_partial_edit_goldens.json>)
pins three minimal edits over a real `scanpy 1.12.5` source snapshot:

```text
threshold_normalize_max_fraction  max_fraction default 0.05 -> 0.06
parameter_sqrt_layer              pp.sqrt(layer=...) pass-through
function_restore_verbosity        restore settings.verbosity on error
```

The snapshot records 136 file hashes and a tree hash; each golden keeps the
other 135 snapshot files byte-identical. A pinned Docker image carries the real
scientific dependencies:

```powershell
docker build -f deploy/Dockerfile.bio-goldens `
  -t scipal-bio-goldens:scanpy-1.12.5 deploy
```

Default tests are structural only. The real Docker execution is env-gated:

```powershell
$env:SCIPAL_BIO_GOLDENS = "1"
python -m unittest tests.test_code_materialization_bio_goldens -v
```

See [the bio goldens plan](../docs/plans/2026-12-28-harness-real-bio-goldens-plan.md)
and [baseline audit](../docs/audits/2026-12-28-harness-real-bio-goldens-baseline.md).

## P1 multi-language goldens (R / dplyr 1.1.4)

[dplyr_r_partial_edit_goldens.json](<../tests/fixtures/code_materialization/dplyr_r_partial_edit_goldens.json>)
pins three R goldens over a CRAN `dplyr 1.1.4` source subset:

```text
threshold_near_tolerance        near default tolerance exponent 0.5 -> 0.75
parameter_rule_width            rule() explicit width parameter
function_rule_nonpositive_width rule() clamp negative width to zero
```

The pinned R image carries `R 4.5.0`, `testthat 3.2.3` and the dplyr
dependencies needed by the DESCRIPTION metadata:

```powershell
docker build -f deploy/Dockerfile.r-goldens `
  -t scipal-r-goldens:r-4.5.0 deploy

$env:SCIPAL_R_GOLDENS = "1"
python -m unittest tests.test_code_materialization_r_goldens -v
```

R `Suggests` are treated as optional during H5.5 dependency checks, and the
interpreter entry `R` in `Depends:` is not treated as an R package. See
[the R goldens plan](../docs/plans/2026-12-28-harness-r-goldens-plan.md) and
[baseline audit](../docs/audits/2026-12-28-harness-r-goldens-baseline.md).

## P1 Bioconductor goldens (R / limma 4.1.5)

[limma_r_bioconductor_goldens.json](<../tests/fixtures/code_materialization/limma_r_bioconductor_goldens.json>)
pins three pure-base-R goldens over a real Bioconductor `limma 4.1.5` source
subset (`logsumexp.R`, `chooseLowessSpan.R`, `weightedmedian.R`):

```text
threshold_logcosh_small                small-x logcosh threshold 1e-4 -> 1e-3
parameter_lowess_span_max              chooseLowessSpan max.span parameter
function_weighted_median_na_weights    weighted.median na.rm drops NA weights
```

Reuses the existing `scipal-r-goldens:r-4.5.0` image and testthat; no new
image or package install is required:

```powershell
$env:SCIPAL_R_BIO_GOLDENS = "1"
python -m unittest tests.test_code_materialization_r_bioconductor_goldens -v
```

See [the limma Bioconductor plan](../docs/plans/2026-12-28-harness-r-bioconductor-goldens-plan.md)
and [baseline audit](../docs/audits/2026-12-28-harness-r-bioconductor-goldens-baseline.md).

## P1 AnnData goldens (anndata 0.13.5)

[anndata_partial_edit_goldens.json](<../tests/fixtures/code_materialization/anndata_partial_edit_goldens.json>)
pins three goldens over the real anndata `0.13.5` package source subset
(`_settings.py`, `utils.py`):

```text
threshold_h5_copy_min_rows          chunked h5 copy row threshold 1000 -> 512
parameter_index_unique_start        make_index_unique start parameter
function_ensure_df_empty_sparse     empty DataFrame is not all-sparse
```

Reuses the existing `scipal-bio-goldens:scanpy-1.12.5` image (Python 3.12 +
anndata 0.13.5); no new image or package install is required:

```powershell
$env:SCIPAL_ANNDATA_GOLDENS = "1"
python -m unittest tests.test_code_materialization_anndata_goldens -v
```

See [the AnnData plan](../docs/plans/2026-12-28-harness-anndata-goldens-plan.md)
and [baseline audit](../docs/audits/2026-12-28-harness-anndata-goldens-baseline.md).

## P1 Nextflow / nf-test goldens

[nfcore_scrnaseq_nextflow_goldens.json](<../tests/fixtures/code_materialization/nfcore_scrnaseq_nextflow_goldens.json>)
pins a local process golden over a real `nf-core/scrnaseq 4.2.0` source subset:

```text
function_parse_cellrangermulti_exec
  call the real check_cellrangermulti.py helper through python3 from projectDir
```

The pinned `scipal-nextflow-goldens:nf-test-0.9.5-nxf-25.10.4` image carries
Nextflow 25.10.4, nf-test 0.9.5, nf-schema 2.5.1 and a preloaded Nextflow
one-jar for offline execution:

```powershell
docker build -f deploy/Dockerfile.nextflow-goldens `
  -t scipal-nextflow-goldens:nf-test-0.9.5-nxf-25.10.4 deploy

$env:SCIPAL_NEXTFLOW_GOLDENS = "1"
python -m unittest tests.test_code_materialization_nextflow_goldens -v
```

H5.5 runs Nextflow/nf-test in a writable copy of the verified workspace under
`/tmp`, with `NXF_HOME` and `NXF_OFFLINE` pointing at the offline distribution;
the host workspace remains read-only. The real integration is slow (about two
minutes for the single-process golden and about 7.5 minutes for the full
pipeline golden) and env-gated. A second golden runs the complete
`nf-core/scrnaseq` 4.2.0 pipeline (`main.nf`, workflows, subworkflows, modules,
conf, bin, assets) in `nextflow run -stub-run` mode over 9 processes; see
[the full pipeline goldens plan](../docs/plans/2026-12-29-harness-nextflow-full-pipeline-goldens-plan.md)
and [baseline audit](../docs/audits/2026-12-29-harness-nextflow-full-pipeline-goldens-baseline.md).
See also
[the Nextflow goldens plan](../docs/plans/2026-12-28-harness-nextflow-goldens-plan.md)
and [baseline audit](../docs/audits/2026-12-28-harness-nextflow-goldens-baseline.md).

## Docker goldens scheduling

`.github/workflows/docker-goldens.yml` runs the env-gated Docker goldens
(`packaging`, `scanpy`, `r`, `nextflow`) on a self-hosted Windows runner,
weekly by schedule and on manual `workflow_dispatch`. A local equivalent is:

```powershell
python scripts/run_docker_goldens.py --suites all `
  --output artifacts/docker-goldens-latest.json
```

The runner writes per-suite status, `failure_code`, duration, image id and
output tails; the workflow uploads the JSON report even on failure. Pinned
images must already exist on the runner. See
[the Docker goldens scheduling plan](../docs/plans/2026-12-28-harness-docker-goldens-scheduling-plan.md)
and [baseline audit](../docs/audits/2026-12-28-harness-docker-goldens-scheduling-baseline.md).

## Mainline integration

H5.3-H5.6 are now connectable to the `CodeWorkspace` / `CodeDerivation`
mainline through `services.runtime.code_materializations` and the
`/api/bio/code-derivations/<id>/materialize` /
`/api/bio/code-materializations/<id>/validate` /
`/api/bio/code-materializations/<id>/harness` routes.

The materialization record binds the H5 patch, bundle, signed sandbox
validation, derivation test status and Harness run/replay IDs. Materialize,
validate and harness actions require a human action; H5 evidence never
auto-freezes a derivation or creates a ToolRelease. See
[the mainline integration plan](../docs/plans/2026-12-28-h5-mainline-integration-plan.md).

## Search

```bash
SCIPAL_CODE_READ_DSN=... python -m code_rag.search \
  "normalize total counts" --library-id lib_xxx --top-k 5
```

P3 smoke (10 questions):

```text
Hit@1 0.80
Hit@5 1.00
```

## Ingest

```bash
SCIPAL_CODE_DSN=... python -m code_rag.ingest \
  --repo G:/repos/scanpy-1.12.5 \
  --library-id lib_xxx \
  --repo-url https://github.com/scverse/scanpy \
  --ref 1.12.5 --language python
```

## Manifest

```text
code_rag/manifest.json
```

Capabilities are declared, but only `health` is implemented in P1.
