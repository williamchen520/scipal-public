# Code Capability Golden Tasks — 2026-12-18

## Purpose

Deterministic regression contracts for the code capability pipeline. They are
not model-quality benchmarks and do not execute generated code.

## Fixtures

```text
tests/fixtures/code_capability/parameters.json
tests/fixtures/code_capability/proposal.json

tests/test_code_capability_golden.py
```

## Covered cases

```text
python_argparse_with_hidden_threshold
nextflow_params
r_shell_yaml_snakemake
proposal_contract_golden
```

## Assertions

```text
effective parameter name/source/default
critical parameter list
hidden critical constant list
CodeProposal files/citations/parameter metadata
```

## Run

```text
python -m unittest tests.test_code_capability_golden -q
```

## Limitations

```text
Deterministic fake completion/search; no LLM quality measurement.
Generated code is proposed only; sandbox/review/promotion are covered separately.
Real DSH ACP model execution remains blocked on model credentials.
```
