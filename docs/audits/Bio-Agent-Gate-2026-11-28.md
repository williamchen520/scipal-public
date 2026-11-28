# Bio Agent 门禁 P0/P1/P2 变更日志

> 日期：2026-11-28
> 范围：bio 插件契约 + 静态边界门禁 + bridge 运行时契约
> 状态：P0/P1/P2 完成；P3 待做

## 新增

```text
agent_plugins/bio/                      插件根，当前仅 __init__
agent_plugins/_sdk/contracts.py         BioInput / BioArtifact / BioFailure
agent_plugins/_sdk/bridge.py            运行时校验 / scope 拒绝 / 异常信封
agent_plugins/_sdk/fixtures/            三个合成 fixture
scripts/bio_boundary_guard.py           AST 静态边界门禁
tests/test_bio_contracts.py             5 个契约测试
tests/test_bio_boundary_guard.py        7 个门禁测试
tests/test_bio_bridge.py                7 个运行时测试
docs/architecture/Bio-Agent-Gate-Decision.md  决策表
```

## 修改

```text
codemap.md                              增加 bio 插件模块与禁止依赖
scripts/export_codemap.py               生成 bio 行
SDD.md                                  “生物信息 Agent 接入-门禁约束”
contract/hitl.spec.json                 bio_agent 段
tests/test_hitl_sdd.py                  bio artifact-only 断言
.github/workflows/arch-guard.yml        bio boundary step
```

## 门禁规则

```text
allow:
  agent_plugins._sdk
  stdlib
  numpy/scipy/pandas/sklearn/anndata/scanpy/h5py/pyarrow/pydantic

block:
  services.* / routes.* / mcp_server.* / db.*
  claims/arbitration/publication/harness 裸 SQL
  自定义 retry/backoff
  直调 transition/ensure_case/evaluate_subject
  相对 import 越过 bio 目录
```

## 验证

```text
bio boundary OK
codemap OK
28 tests pass
```

## P2 运行时契约

```text
BioBridge.dispatch
  validate_input
  scope_rejected（不调用 plugin）
  plugin.run
  validate_output / validate_failure
  native exception -> tool_error
  自由文本 -> tool_error
  artifact 携带 claim/arbitration 状态 -> tool_error
```

## 未做

```text
P3 core baseline 三条 + bio harness assertions
真实 bio agent
```

## 说明

本轮只建立契约、静态门禁和 bridge 运行时校验，不接入真实生信执行器。P3 完成前，bio 插件不能进入生产分派。
