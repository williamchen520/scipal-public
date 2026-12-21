# Package Workbench UI (C7)

`frontend/package-workbench.html` is a read-only, model-independent workbench
for inspecting the C0-C6 bundle and recording a local decision preview.

## Bundle sections

```text
profile         PackageProfile
graph           PackageGraph
rules           BioCodeRules result
plan            RefactorPlan
compatibility   Compatibility Gate result
proposal_gate   CodeProposalGate + test/golden attestation summary
architecture_diagnostics  Archify/Code Intelligence read-only diagnostics
```

## UI sections

```text
包概要           package/version/snapshot + rule gate
包图谱           nodes, edges, public API
RefactorPlan     impact, import rewrites, shim, tests, risks
API Diff / 验证  verdict, API diff, test/golden summary
Proposal Gate   status, promotion_ready, blocking/pending, tests.attested
Architecture Diagnostics  boundary count, summary, analyzer/config digest, findings
人工决定         approve / reject + reason + download decision JSON
```

## Boundaries

```text
no backend route added
no code execution
no production file write
approval buttons produce a local decision preview
audit-chain persistence is a separate human-approved backend action
```

## Test fixture

`frontend/e2e/package-workbench-fixture.json` is used by the Playwright
regression test.

## Building a real bundle

```powershell
python scripts/build_package_workbench_bundle.py `
  --root . `
  --snapshot-id snap_demo `
  --commit abc123 `
  --out artifacts/package-workbench-bundle.json
```

Optional sections can be merged from artifacts with `--gate`, `--diagnostics`,
`--plan` and `--compatibility`. A raw Archify `findings.json` passed to
`--diagnostics` is normalized to the workbench diagnostics shape using the
bundle snapshot/commit. The command only reads the package and writes the
requested JSON bundle, including `bundle_digest`.

The page accepts either a local JSON file or a same-origin URL input.
`package-workbench.html?bundle=/path/to/bundle.json` loads the bundle on open;
cross-origin bundle URLs are rejected.

The primary Vue frontend also renders `PackageWorkbenchPanel` on `/bio/code`.
It accepts the same bundle schema, shows profile / graph / rules / gate /
diagnostics, and downloads the same local decision JSON. After a preview, the
panel can submit the decision to `POST /api/code/review-decisions`, which writes
`code.review.decided` through the human-action gate. The panel also sends the
bundle; when `bundle` is present the API recomputes its canonical digest and
rejects a mismatching decision digest. If no separate `plan` is supplied, the
API derives `plan_digest` from `bundle.plan`. The legacy
`frontend/package-workbench.html` remains available as a governed exception.

Recorded decisions can be read through the audit query:

```text
GET /api/audit?aggregate_type=code_review&action=code.review.decided
```

## Recording a local decision

```powershell
python scripts/record_workbench_decision.py `
  --decision artifacts/package-workbench-decision.json `
  --workspace-id ws_demo `
  --actor reviewer `
  --bundle artifacts/package-workbench-bundle.json `
  --plan artifacts/refactor-plan.json `
  --json
```

The command requires an approved/rejected decision and a human actor. It
records `code.review.decided` (including package/version/snapshot/commit,
reason, bundle digest and plan digest) into the audit chain. When `--bundle`
is supplied, the decision `bundle_digest` must match the bundle content. The
workbench button still only produces the local decision JSON; this command is
the explicit persistence step.
