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
```

## UI sections

```text
包概要           package/version/snapshot + rule gate
包图谱           nodes, edges, public API
RefactorPlan     impact, import rewrites, shim, tests, risks
API Diff / 验证  verdict, API diff, test/golden summary
人工决定         approve / reject + reason + download decision JSON
```

## Boundaries

```text
no backend route added
no code execution
no production file write
approval buttons produce a local decision preview
audit-chain persistence is the C9 integration step
```

## Test fixture

`frontend/e2e/package-workbench-fixture.json` is used by the Playwright
regression test.
