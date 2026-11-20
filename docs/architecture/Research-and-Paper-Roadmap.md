# 研究与论文路线图

> 日期：2026-11-17  
> 适用：Solo / SciPal 当前阶段  
> 目的：把“检索实验、BO 插件、三篇预印本、外部发布”拆成可跟踪事项

---

## 1. 状态图例

```text
DONE        已完成
PARTIAL     部分完成，剩余被阻塞
NEXT        下一步
BLOCKED     等待前置条件
FROZEN      冻结，不继续投入
DEFERRED    方案保留，暂不实施
GATE        需要评审/数据才能继续
```

---

## 2. 当前基线

```text
检索 trace / parity           DONE
Audit Record / facet / claim  DONE
审计队列 UI/API               DONE
关系图谱                      FROZEN
LLM/BO 多参数搜索             DEFERRED
post-rerank λ=0.1             CANDIDATE，未接基座
```

---

## 3. 工作流

### W1：检索线收口

| ID | 事项 | 状态 | 前置 | 完成标准 |
|---|---|---|---|---|
| W1.1 | BO 独立插件契约 | DONE | 本文档 | plugin.toml + 纯 BO 服务 + 测试 |
| W1.2 | BO 插件默认关闭 | DONE | W1.1 | 不加载时核心仍启动 |
| W1.3 | BO 建议/观测审计 | DONE | W1.2 | 每次 suggest/observe 有记录 |
| W1.4 | 离线小实验 | BLOCKED | dev≥100 | 比较 review_burden / miss rate，不只看 recall |
| W1.5 | 检索线冻结 | GATE | W1.3 | 不再改检索排序/参数 |

规则：

```text
W1.4 数据不足时，不跑 BO
BO 插件只是“可选工具”，不是默认链路
```

### W2：P2 文献 RAG / audit（优先）

| ID | 事项 | 状态 | 依赖 | 产出 |
|---|---|---|---|---|
| W2.1 | 固定研究问题 | DONE | 无 | audit-first vs recall-only |
| W2.2 | S1 / gold 整理 | DONE | 无 | 50 题 + 分层 |
| W2.3 | 负结果整理 | DONE | 无 | 关系图谱/曝光偏差/锚点缺失 |
| W2.4 | 证据账本对照 | NEXT | W2.2 | E1 done；E2 改为账本分析，不做 anchor 标注 |
| W2.5 | 预印本初稿 | PARTIAL | W2.3/W2.4 | P2 draft written; bibliography/figures/review TODO |

主张边界：

```text
可以说：高 recall 仍需审计；引用覆盖不等于证据支持
不能说：audit 已经消除漏检；系统已全面可审计
```

### W3：P1 平台 / MCP / SDK

| ID | 事项 | 状态 | 依赖 | 产出 |
|---|---|---|---|---|
| W3.1 | 双层 MCP 图 | NEXT | 无 | 北向/南向/内部 SDK 图 |
| W3.2 | 插件隔离实验 | NEXT | data_sandbox | 启用/禁用/删除 |
| W3.3 | 外部插件模板 | DONE | 无 | scripts/new_plugin.py + 指南 |
| W3.4 | 平台对照实验 | BLOCKED | W3.2 | MCP vs in-process |
| W3.5 | 预印本初稿 | BLOCKED | W3.4 | arXiv draft |

边界：

```text
写“可被编排的科研能力基座”
不写“多智能体调度器”
除非 scheduler 真的存在
```

### W4：P3 CodeRAG

| ID | 事项 | 状态 | 依赖 | 产出 |
|---|---|---|---|---|
| W4.1 | 代码任务 benchmark | PARTIAL | 无 | 设计完成，任务集未建 |
| W4.2 | proposal→apply→sandbox 指标 | NEXT | 已有链路 | 成功率/安全/失败类型 |
| W4.3 | 失败分类 | NEXT | W4.2 | 错误 taxonomy |
| W4.4 | 预印本初稿 | BLOCKED | W4.2/W4.3 | arXiv draft |

---

## 4. 论文顺序

```text
P2 文献 RAG / audit
  -> P1 平台 / MCP / SDK
  -> P3 CodeRAG
```

理由：

```text
P2 证据最强、负结果最完整、不依赖外部采用
P1 需要 P2 发布后吸引外部使用者
P3 需要更完整的 benchmark
```

不要三篇并行。

---

## 5. 论文就绪闸门

每篇必须同时满足：

```text
[ ] 研究问题一句话
[ ] 与最近工作的差异
[ ] 可复现 artifact
[ ] baseline + 主指标
[ ] 至少一个负结果/失败分析
[ ] 人工评审样例
[ ] 数据/模型许可证
[ ] 作者贡献说明
[ ] 不夸大边界
```

未满足：

```text
不投预印本
不写“首次”“全面”“最优”
```

---

## 6. 外部发布（research preview）

定位：

```text
research preview
不是生产产品
不是免费托管服务
```

必须准备：

```text
[ ] Docker 一键启动
[ ] 稳定 API / plugin ABI
[ ] plugin template
[ ] 最小 benchmark
[ ] audit 样例
[ ] LICENSE
[ ] CONTRIBUTING
[ ] 版本兼容策略
[ ] 不包含私有数据/密钥
```

外部用户：

```text
不是自动作者
贡献按 CONTRIBUTING 记录
```

---

## 7. 现在不要做

```text
不要三篇并行
不要为论文补“漂亮指标”
不要重新打开关系图谱
不要让 BO/LLM 自动改基座
不要发布未审计的数据
不要把工程 demo 写成科学发现
```

---

## 8. 最近 7 天

```text
[ ] W1.1 BO 插件契约
[ ] W1.2 默认关闭 + 边界测试
[ ] W2.1 P2 研究问题定稿
[ ] W2.3 负结果索引
[ ] W3.1 双层 MCP 图
```

---

## 9. 一句话

```text
先把基座变成别人能复现的实验平台
自己保留审计、评测、负结果这三件最难外包的事
```

---

就绪闸门：[Preprint-Readiness.md](Preprint-Readiness.md)


---

## 10. 产品方向（2026-11-18 确认）

选择 **B 线路**：

```text
SciPal = 可审计的科研自动化平台
手稿润色 = 下游应用，不是核心
```

主线：

```text
evidence ledger
审计优先检索
human-in-the-loop
error lifecycle
MCP / plugin
```

非主线：

```text
论文润色工作台
DOCX 批注编辑器
通用写作助手
```

硬件策略：

```text
审计/检索：CPU + PostgreSQL，4060 足够
润色 L1b：4B/7B 可选，不阻塞平台
云端：不进入默认链路
```

判断标准：

```text
增加一个功能，是否让科研执行更可审计、更可复现？
是 -> 主线
否 -> 应用层，后置
```


---

## 11. 当前写作优先级（2026-11-18 追加）

```text
P2 先写
P1 后写
P3 等任务集
manuscript-polish 暂缓
```

P2 草稿：

```text
papers/P2-audit-first/main.md
papers/P2-audit-first/README.md
```

规则：

```text
不为了论文补“漂亮实验”
没做的写 TODO
不写 SOTA / 生产可用 / 外部用户
```
