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

## HITL invariants

| Invariant | Acceptance | Test | Status |
|---|---|---|---|
| `I1` | 不可跳过 H1–H5；每次迁移写事件 | `tests/test_hitl_invariants.py::test_i1_transition_cannot_skip` | covered |
| `I2` | arbitration 核心不 import claims/review/agents | `tests/test_hitl_invariants.py::test_i2_arbitration_core_does_not_import_claims` | covered |
| `I3` | agents 不直接写 arbitration 表 | `tests/test_hitl_invariants.py::test_i3_agents_do_not_write_arbitration_tables` | covered |
| `I4` | working → formal 必须过 scope gate | `tests/test_hitl_invariants.py::test_i4_working_scope_fails_formal_gate` | covered |
| `I5` | formal 必须有 evidence/snapshot/anchor | `tests/test_hitl_invariants.py::test_i5_formal_requires_snapshot_and_anchor` | covered |
| `I6` | H5 未解决阻断 formal accept | `tests/test_hitl_invariants.py::test_i6_unresolved_conflict_blocks_accept` | covered |
| `I7` | 执行失败只能 retry/failed，不伪造成功 | `tests/test_hitl_invariants.py::test_i7_ingest_failure_is_failed_not_success` | covered |
| `I8` | HITL 状态只能 human action 迁移 | `tests/test_hitl_invariants.py::test_i8_human_action_token_required` | covered |
| `I9` | DSH 编排但不裁决 | `tests/test_hitl_invariants.py::test_i9_dsh_does_not_write_adjudication_tables` | covered |
| `I10` | 每次状态迁移写 audit | `tests/test_hitl_invariants.py::test_i10_state_transition_writes_audit` | covered |
| `I11` | Harness 不写 claims/publication/arbitration | `tests/test_hitl_invariants.py::test_i11_harness_does_not_write_claims_or_arbitration` | covered |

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
