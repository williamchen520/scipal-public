# Compatibility Gate v0

`code_rag.compatibility_gate` compares before/after PackageProfiles and
evaluates test and golden-output evidence without promoting anything.

```python
from code_rag.compatibility_gate import evaluate_compatibility

result = evaluate_compatibility(
    before_profile,
    after_profile,
    tests={"suite": True},
    golden={"golden": True},
    plan=refactor_plan,
)
```

## API diff

```text
public_api_added
public_api_removed
public_api_changed
dependencies_added
dependencies_removed
breaking
version_changed
```

`removed` or `changed` public API names are breaking.

## Verdicts

```text
compatible  API compatible + tests passed + golden matched
breaking    public API removed or changed
blocked     tests or golden output failed
incomplete  tests or golden output not provided
```

Only `compatible` sets `promotable=true`.

## Evidence

```text
before/after package, version, snapshot, commit, profile_digest
test results with failed names
golden results with failed names
plan operation/status/digest
```

The gate does not write files, call an LLM, or run sandbox tests; C5 supplies
the test/golden evidence.
