# Development Model — Solo Lite

> 日期：2026-11-17  
> 适用：1 人，100k–200k 行，多个领域但仍单 owner  
> 来源：**裁剪自 `Development-Model-v2-Advanced.md`**（团队版）  
> 定位：不是团队版，不能假装有独立 review / merge queue  
> 执行手册：[Solo Lite 执行手册](Solo-Lite-Execution-Guide.md)  
> 代码预算：[150k ADR](Code-Budget-ADR.md)  
> 插件契约：[Plugin Contract](Plugin-Contract.md)

---

## 1. 裁剪原则

```text
保留：能防错的机器门禁
保留：能减少上下文切换的 worktree
保留：能证明可回滚的 staging/事件
去掉：多人角色分工、强制 merge queue、复杂 RACI
```

---

## 2. 与进阶版差异

| 能力 | 进阶版 | Solo Lite |
|---|---|---|
| 领域 owner | 6 个 owner | 1 人全兼 |
| 独立 review | verifier 角色 | 自审清单 + 延迟复核 |
| merge queue | 强制 | 可选，默认关闭 |
| 并行 agent | 多领域并行 | 最多 2 个，禁止同文件 |
| RACI | 完整 | 不写，按时间分离 |
| staging | 发布门禁 | 发布候选才跑 |
| 指标 | 团队指标 | 个人趋势，不看 PR 数 |
| 事件账本 | 团队部署 | 个人部署/回滚 |

---

## 3. 单人也要保留的

```text
route manifest --check
import boundaries --strict
domain ownership --strict
local_gate
impact_analysis
migration lock
staging smoke（发布前）
deploy/rollback event
test duration
```

这些不是团队流程，是**防自己犯错**。

---

## 4. 日常节奏

### 每日

```text
1. 选一个任务（S/M，不超过 1 个 L）
2. 建 worktree（风险任务必须）
3. 改代码 + 测试
4. local_gate
5. 自审清单
6. 合并
```

### 每周

```text
1. 跑一次 full tests + opt-in integration
2. 看 test duration 趋势
3. 看 impact_analysis 是否有跨领域变更
4. 清理 worktree/分支
5. 更新一个 ADR/契约（如有）
```

### 每月

```text
1. staging 从零启动一次
2. migration lock 检查
3. 一次 rollback 演练
4. 指标复盘（排除自动化 PR）
5. 删除/归档过期文档
```

---

## 5. 单人 WIP 限制

```text
同时进行任务：1 个
同时 worktree：最多 2 个
同时 agent：最多 2 个
同一文件并行修改：禁止
单任务跨领域：不超过 2 个领域
```

超过就拆任务，不硬做。

---

## 6. 任务尺寸

```text
S   < 1 小时，单文件/单测试
M   半天，单领域
L   1–2 天，跨 2 领域，必须 worktree
XL  拒绝，先拆
```

---

## 7. 自审清单（替代独立 review）

```text
[ ] 我是否改了契约？改了就更新 domains/routes/测试
[ ] 我是否跨领域 import？影响分析是否解释
[ ] 失败路径是否有测试？
[ ] 回滚是否可行？
[ ] 新代码是否有证据/来源？
[ ] 是否引入了未记录的环境依赖？
```

风险变更（认证/DB/检索/部署）：

```text
隔至少 1 小时再自审一次
或让 verifier agent 做反例检查
```

---

## 8. 发布前的最小门禁

```text
1. local_gate
2. full tests
3. impact_analysis
4. staging up + 登录/关键路径
5. migration lock
6. deploy event
7. 回滚路径写清楚
```

没有真实 staging 数据时：

```text
只能声明“启动 smoke 通过”
不能声明“发布验证通过”
```

---

## 9. 单人风险

```text
bus factor = 1
自审盲区
上下文切换
没有 on-call
```

缓解：

```text
小 PR
契约/测试作为外部记忆
worktree 隔离
staging/回滚演练
决策写 ADR
```

---

## 10. 什么时候升级到进阶版

任一触发：

```text
第二个开发者
代码 > 200k 行
同时维护 > 2 个发布分支
出现跨领域反复冲突
外部用户/合规要求
生产事故需要复盘
```

升级动作：

```text
启用 Advanced 的 domain owner / RACI
启用 merge queue
引入独立 verifier
把 Solo 的自审清单变成团队 review checklist
```

---

## 11. 一句话

```text
Solo Lite 不是“简化版瞎写”，
而是把团队流程压缩成一个人能每天执行的防错闭环。
```

不能因为一个人，就跳过：

```text
契约
测试
staging
回滚
事件记录
```
