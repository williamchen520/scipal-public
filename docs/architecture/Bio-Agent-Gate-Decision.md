# Bio Agent 门禁决策表

> 日期：2026-11-28
> 状态：Accepted；P0/P1/P2/P3（fixture baseline）已落地
> 范围：接入生信 Agent 前的边界门禁
> 原则：契约先行、边界清晰、边用边长；违规直接阻断，不做软警告

## 1. 决策总表

| ID | 决策 | 取舍 | 落地 | 状态 |
|---|---|---|---|---|
| D1 | bio 插件放到 `agent_plugins/bio/` | 与 core 物理分开，便于扫描和隔离 | 新建插件根 + `__init__.py` | Accepted |
| D2 | 只允许 bio 通过 `agent_plugins._sdk` 访问 SciPal | 黑名单会漏；allowlist 强制新增依赖走评审 | `bio_boundary_guard.py` | Accepted |
| D3 | 静态门禁用 AST，不用正则/注释豁免 | 注释豁免必然被用来放临时 hack | 扫描 import / SQL / retry / domain 调用 | Accepted |
| D4 | 禁止 bio 直接 import `services.*` / `routes.*` / `mcp_server.*` / `db.*` | 防止插件渗透核心域 | AST import 拦截 | Accepted |
| D5 | 禁止 bio 出现 `claims` / `arbitration` / `publication` / `harness` 裸 SQL | 插件只能产出 Artifact | SQL 字符串/AST 拦截 | Accepted |
| D6 | 禁止 bio 自定义重试/失败调度 | 统一走 execution failure/retry | 函数/类/装饰器/import 拦截 | Accepted |
| D7 | bio 输出必须是 `BioArtifact`，不能自由文本进仲裁 | 保证审计字段完整 | `_sdk/contracts.py` | Accepted |
| D8 | bio 不能改 claim/arbitration 状态 | 状态变更只归 domain/human | 契约禁止状态字段 | Accepted |
| D9 | bio 异常必须返回 `BioFailure` | 原生异常不击穿主流程 | 统一异常结构 | Accepted |
| D10 | Harness 先锁三条核心基线，再做 bio 断言 | 当前只有 reference 基线，不能假称全量 | P3 分阶段 | Accepted |
| D11 | CI 插件失败阻断该 PR；运行时插件失败只标记 unavailable | 不能把坏插件合进去，也不能拖垮核心 | P3 | Accepted |
| D12 | codemap/SDD 同步标记 bio 路径和门禁 | 防止文档与门禁漂移 | 生成 codemap + SDD 章节 | Accepted |
| D13 | 门禁规则变更必须走架构评审、SDD 更新、人类批准 | 防止“临时放宽” | 决策表 + PR 模板 | Accepted |
| D14 | 不新建第三套平行 CI；扩展现有 arch-guard | 避免重复门禁和绕过 | 接入 `arch-guard.yml` | Accepted |

## 2. 不采纳的原文内容

| 原文 | 问题 | 处理 |
|---|---|---|
| `domain.arbitration` / `db.claim_write` / `execution.failure_retry` | 实际不存在这些模块 | 映射到 `services/*`，新增 SDK facade |
| `bridge.contract` 作为现有模块 | 现有是 DSH bridge，不是 bio bridge | 新建 `agent_plugins/_sdk` |
| “全部主流程永久基线” | 当前没有完整快照 | 降级为三条核心基线 |
| “插件失败永不阻断核心” | 混淆 CI 与运行时 | 拆成 CI 阻断 / 运行时隔离 |
| 注释豁免 | 会被临时 hack 利用 | 不提供豁免 |

## 3. 分层门禁

### P0 契约

```text
agent_plugins/_sdk/contracts.py
  BioInput
  BioArtifact
  BioFailure
  BioPluginPort
agent_plugins/_sdk/fixtures/
```

### P1 静态提交扫描

```text
scripts/bio_boundary_guard.py
tests/test_bio_boundary_guard.py
CI: arch-guard
```

### P2 Bridge 运行时

```text
agent_plugins/_sdk/bridge.py
  validate_input
  validate_output
  validate_failure
```

### P3 Harness

```text
core baseline:
  arbitration case -> decision
  claims working -> formal gate
  HITL pending -> reviewing -> accepted/rejected
bio assertions:
  BioArtifact / BioFailure / audit fields
```

## 4. 升级路径

如果未来业务确实需要改 domain 仲裁、状态机、主表结构：

```text
1. 先写架构评审
2. 更新 SDD.md
3. 更新门禁规则和测试
4. 人类批准
5. 再开发
```

禁止：

```text
先写代码再补评审
用注释/临时分支绕过
直接放宽 allowlist
```

## 5. 验收

```text
违规 import -> 拦截
裸写 SQL -> 拦截
自定义 retry -> 拦截
直调 domain -> 拦截
注释中的违规 import -> 不豁免
合法 SDK import -> 通过
```
