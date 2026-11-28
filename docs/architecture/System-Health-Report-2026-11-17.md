# SciPal 系统健康检查报告

> 日期：2026-11-17  
> 范围：D0–D4 开发治理改造中发现的问题  
> 结论：**能运行，不等于稳定、可重复、可交付。**

---

## 1. 总体判断

```text
可运行性       高
可重复性       中
可观测性       低
可回滚性       中（有工具，缺真实演练）
契约一致性     中（有门禁，仍靠人维护）
多人可维护性   低（单 owner）
```

当前系统更像：

```text
一台能跑的实验装置
```

还不是：

```text
一条可复现的交付流水线
```

---

## 2. 已经证明“能跑”的部分

```text
1357 tests OK (22 skipped)
298 route+method
6 domains
import violations 0
domains=6 errors=0
migration lock 59 files
staging app healthy @5002
CodeRAG 本地 10 库可检索
```

这些是真实结果，不是估算。

---

## 3. 发现的问题

### P0：会导致错误结果或错误隔离

| 问题 | 证据 | 状态 |
|---|---|---|
| CodeRAG 库列表未按 workspace 过滤 | 修复前 proxy 直接透传全部 code 库 | 已修 |
| code-api 通过 env_file 拿到全部生产 DSN | 修复前含 PG/CORPUS/AUTH | 已修 |
| git sync 回滚不恢复 BM25 | 失败回滚后 health `0 != 2` | 已修 |
| tenancy bootstrap `role_id` 冲突写错 | staging `excluded.role` | 已修 |
| 自索引未跳过 venv | 第一次扫描整个虚拟环境 | 已修 |

### P1：会导致“看起来对、其实不可复现”

| 问题 | 证据 | 状态 |
|---|---|---|
| 路由/架构文档漂移 | 286 vs 298，ARCHITECTURE.json 指向已删除文件 | 已修，但仍是人工维护 |
| pyproject BOM 导致版本解析失败 | package_version 退化成 commit hash | 已修 |
| `project_name` upsert 不更新 | 二次 ingest 仍为空 | 已修 |
| DOI 文件名解析错误 | 三位年份/连字符返回 None | 已修 |
| staging 端口/模式错误 | 5001 占用；APP_MODE=STAGING 非法 | 已修 |
| staging tenancy 空库 | auth 表建了，但登录未验证 | 已做空库 smoke |

### P2：能力边界，不是 bug

| 问题 | 证据 | 状态 |
|---|---|---|
| 1M 文件树延迟不合格 | broad P50 4.23s / P95 5.0s | 未解决 |
| CodeRAG 回答只校验引用 ID | 不能证明每句无幻觉 | 已知边界 |
| 环境元数据只覆盖新 ingest | 旧 snapshot 只有 ref fallback | 部分 |
| 执行沙箱不存在 | 不能跑生成代码 | 未开始 |
| staging 无真实业务数据 | 只验证空列表 | 已知 |
| 没有生产 deploy/rollback 事件 | rollback_time=null | 未发生 |

---

## 4. 分阶段看 D0–D4

### D0 领域/契约

```text
优点：6 个领域、路径、依赖、测试已机器校验
问题：owner 全是同一人；“允许依赖”仍是文档约定
风险：领域边界靠 import 检查，业务语义仍靠人
```

### D1 staging

```text
优点：独立项目名、卷、端口、库名；启动前拒绝非 staging DSN
问题：schema-only，无业务数据；code-api 曾 unhealthy
风险：staging 通过 ≠ 生产等价
```

### D2 worktree / merge queue

```text
优点：worktree 创建/删除可用；merge_group 门禁已写
问题：GitHub merge queue 未开启；没有真实并行 agent 跑过
风险：多人/多 agent 仍可能改同一文件
```

### D3 影响分析

```text
优点：changed -> domains/tests/contract surfaces
问题：静态 import 近似；route candidates 粗匹配
风险：跨领域真实影响仍需人确认
```

### D4 指标

```text
优点：PR size/lead time/test duration/rollback 事件都有工具
问题：998 PR 含自动化；lead time 0.04h 不是人工效率
风险：指标会被误读；failure rate 只是 label
```

---

## 5. 为什么“能跑”不等于“健康”

```text
1. 同一功能可能只在当前机器/当前数据上通过
2. staging 没有真实数据，生产问题不会在 staging 出现
3. 回滚工具存在，但没有真实回滚演练
4. 指标有数，但口径混入自动化
5. 测试很多，但 opt-in 集成测试默认跳过
6. 文档/路由/契约仍可能漂移
```

---

## 6. 可信与不可信

### 可以相信

```text
单元测试覆盖的纯函数
路由/import/domain 门禁
本地 10 库检索
空 staging 启动/登录/列表
```

### 不能直接相信

```text
LLM 回答的每一句
1M 文件树性能
staging 等价于生产
rollback_time
“全部测试通过”= 全部集成路径通过
```

---

## 7. 优先级建议

### 立即

```text
1. 用真实 staging 数据跑一次登录/检索/回答
2. 做一次 staging deploy -> rollback 演练并记录事件
3. 把 opt-in 集成测试纳入阶段门禁
```

### 短期

```text
1. 生产部署前跑 migration lock + staging smoke
2. 回答层加“引用句级校验”或降低承诺
3. 旧 snapshot 环境元数据回填
```

### 中期

```text
1. 1M 文件树方案（分片/预过滤/专用索引）
2. 执行沙箱（仅当开始生成代码）
3. 指标排除自动化 PR
```

---

## 8. 一句话

```text
系统现在“演示能跑”，
但“换台机器、换批数据、换个人维护”还不保证同样结果。
```

这份报告不是否定已有工作，而是明确：

```text
可运行性已经证明
可重复性和可交付性还没有证明
```
