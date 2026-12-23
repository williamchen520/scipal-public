# Code Workbench Hero Case — 2026-12-23

> Status: deterministic local demo; no model call; no production change  
> Story: a plausible proposal is not the same as working scientific code

## The case

```text
task: Add a docstring to add() in src/mathmod.py without changing behavior.
fixture: eval/fixtures/tiny_py_repo
test: test_mathmod
```

A captured local-model proposal looked valid at the proposal layer, but it
replaced the whole source file with only `add()`. The existing `sub()` function
disappeared.

The sandbox test caught the regression:

```text
AttributeError: module 'mathmod' has no attribute 'sub'
```

A corrected proposal that preserves both functions passes the same test.

## Deterministic reproduction

```powershell
python scripts\run_code_workbench_hero_case.py
```

Raw output:

```text
eval/results/code_workbench_hero.json
```

Result:

```text
bad_proposal:
  status: failed
  exit_code: 1
  duration: 3.11 s

good_proposal:
  status: passed
  exit_code: 0
  duration: 2.90 s
```

The story page is available at `/hero-case.html` in the browser workbench.
Presentation script: [Code-Workbench-Hero-Case-Demo-Script.md](Code-Workbench-Hero-Case-Demo-Script.md).

Formal workflow evidence: [hero_formal_workflow_2026-12-23.json](../../eval/results/hero_formal_workflow_2026-12-23.json)
records the same Hero Case through CodeWorkspace -> CodeDerivation -> signed
test -> approved ToolRelease.

## What SciPal contributes

```text
proposal validation
Docker sandbox execution
test execution
failure evidence
human review boundary
audit/provenance path
```

The case does not prove that an agent is scientifically correct. It proves
that a plausible proposal can fail a real test, and that the failure can be
captured before human acceptance.

## Broader provider context

Previous provider evaluation on the same fixture:

```text
local_model: proposal 3/3, sandbox test 0/3
dsh:         proposal 3/3, sandbox test 2/3
ts_agent:    proposal 3/3, sandbox test 2/3
```

Those are small golden-task results, not a production benchmark. This hero
case uses one captured failure to make the trust-layer story concrete.

## Real-data companion

The fixed Scanpy PBMC3K workflow provides the next validation layer: a real
public dataset executed through human-gated steps with recorded artifacts.
See [Scanpy-PBMC3K-Case-2026-12-23.md](Scanpy-PBMC3K-Case-2026-12-23.md).

## Story line

> AI can produce a plausible code change. SciPal checks whether it actually
> works, records why, and leaves the final decision with a human. A valid
> proposal is not the same as valid scientific work.
