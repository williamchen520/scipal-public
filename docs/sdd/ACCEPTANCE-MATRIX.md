# SDD Acceptance Traceability Matrix

> Derived from `contract/spec.json`. This file does not modify the approved
> spec or its approval hash.
>
> Every spec rule must map to an explicit acceptance statement and at least one
> executable test or CI job. Checked by `scripts/check_spec_trace.py`.

| Rule | Acceptance | Test / CI | Status |
|---|---|---|---|
| `architecture.parse` | `ARCHITECTURE.json` parses and exposes a non-empty `api.endpoints` list. | `tests/test_spec_contract.py::test_valid_contract_writes_and_checks`; `scripts/validate_arch.py` in `arch-guard` | covered |
| `architecture.route_unique` | A duplicated `(rule, method)` pair is rejected with a blocking error. | `tests/test_spec_contract.py::test_duplicate_route_is_rejected` | covered |
| `repo.required_paths` | Every declared contract/guard path exists; a missing path is rejected. | `tests/test_spec_contract.py::test_missing_required_path_is_rejected` | covered |
| `contract_tools.stdlib` | Contract tooling imports only the standard library, except the explicit allowlist. | `tests/test_spec_contract.py::test_non_stdlib_import_is_rejected` | covered |
| `runtime.contract_app` | The DSN-free `contract_app:app` route table matches `ARCHITECTURE.json`. | `tests/test_architecture_contract.py::test_architecture_json_matches_flask`; `executable-contract.yml` | covered |

## Supporting checks

These are not separate spec rules, but they guard the approval and exception model:

| Check | Evidence |
|---|---|
| spec changes require approval | `tests/test_spec_contract.py::test_spec_change_without_approval_is_rejected` |
| tampered generated files are detected | `tests/test_spec_contract.py::test_tampered_generated_file_is_detected` |
| expired exceptions fail | `tests/test_spec_contract.py::test_expired_exception_is_rejected` |
| wildcard exceptions fail | `tests/test_spec_contract.py::test_wildcard_exception_is_rejected` |
| unused exceptions fail | `tests/test_spec_contract.py::test_unused_exception_is_rejected` |

## Gaps

```text
- The approved spec has descriptions, not a formal per-rule acceptance field.
- This matrix is the acceptance layer; changing contract/spec.json still
  requires a new human approval hash.
- runtime.contract_app is tested through contract_app, not the production
  DSN-dependent app.
```
