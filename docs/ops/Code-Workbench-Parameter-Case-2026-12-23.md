# Code Workbench Parameter Case — Hidden Critical Threshold

> Date: 2026-12-23  
> Status: deterministic local case  
> Test: `tests.test_code_workbench_parameter_case`

## Case

A plausible QC script exposes `--min-genes` and `--seed`, but also contains a
hidden constant:

```python
THRESHOLD = 0.05
```

The proposal is not obviously wrong. SciPal extracts both the visible CLI
parameters and the hidden critical constant:

```text
critical_parameters:
  THRESHOLD, min_genes, seed

hidden_critical:
  THRESHOLD

THRESHOLD:
  critical: true
  hidden:   true
  default:  0.05
```

## Why it matters

```text
The code may run.
The test may pass.
But a critical scientific parameter is buried in a constant.
```

SciPal makes that fact visible before human review, rather than after a result
is accepted.

## Reproduce

```powershell
python scripts\run_code_workbench_parameter_case.py
```

Result:

```text
eval/results/code_workbench_parameter_case.json

matches:
  critical_parameters: true
  hidden_critical: true
  parameters: true
```

## Three trust axes

```text
1. Does the code work?
   Code Workbench Hero Case -> sandbox test

2. Is the process trustworthy?
   Scanpy PBMC3K Case -> real dataset, human gate, artifacts

3. Are critical scientific parameters visible?
   Hidden THRESHOLD case -> parameter extraction / criticality
```
