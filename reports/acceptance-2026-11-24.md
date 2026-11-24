# Acceptance — 2026-11-24 architecture integrity

基线：`0c86ffe` + 本次审计分支。

## 结果

| 项 | 状态 | 证据 |
| --- | --- | --- |
| P0-1 stale gate | PASS | stale probe: `ok=false`, `not_stale=false`; 非 stale claim: `ok=true` |
| P0-2 excluded disclosure | PARTIAL | `hypothesis_evidence` 返回 count/ids；当前没有 hypothesis review export artifact 路径 |
| P0-3 source_commit | PASS | `contract/spec.json` 移除字段；`spec_compile --check` 绿 |
| P1-1 hooks | PASS | `install_hooks.py --check` -> `.githooks` |
| P1-2 rules view | PASS | `rules_view.py` -> 13 (8 + 5) |
| P1-3 guard negatives | PARTIAL | 4 个 executor 负例；`route-unique-owner` 标 manual |
| P1-4 README counts | PASS | README 不再写裸路由数 |
| P1-5 README parity | PASS | `check_readme_parity.py` -> 1 image |

## 命令

```text
python scripts/spec_compile.py --check      -> CONTRACT_OK
python scripts/validate_arch.py              -> 339/339 OK
python scripts/rules_view.py                 -> 13 rules
python scripts/check_readme_parity.py        -> OK
python scripts/install_hooks.py --check      -> .githooks
python -m unittest tests.test_arch_guard_rules -q -> 4 OK
python -m unittest tests.test_claim_arbitration_gate tests.test_claim_tickets tests.test_hypothesis_candidates tests.test_hypothesis_registry -q -> 11 OK
```

## 未闭合

```text
P0-2 export artifact: no hypothesis review artifact path exists yet
P1-3 route-unique-owner: manual, imports live Flask app
P1-4 仍有 json_routes=339 的示例输出块，不是裸 route+method 计数
```

## 判定

```text
可合并：P0-1 P0-3 P1-1 P1-2 P1-4 P1-5
需继续：P0-2 的正式 export 路径；P1-3 route unique 的反例
```
