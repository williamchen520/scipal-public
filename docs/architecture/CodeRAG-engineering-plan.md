> 已被 v2 取代：见 `CodeRAG-engineering-plan-v2.md`。v1 的 0.85 门槛已废弃。

# CodeRAG 工程计划表

> 日期：2026-11-15  
> 依据：`CodeRAG-investigation-plan.md`、`CodeRAG-finetune-survey.md`、C0–P2 实测  
> 原则：扩库是必要条件，不是充分条件；先工程，后模型；不拿开发集当 held-out

---

## 0. 当前基线

```text
主库            2 个（Scanpy / nf-core-rnaseq）
code_units      2595
code_symbols    2595
imports         2249，resolved 525
cross-file      1388
alias 后跨库     file@1 0.80
严格自然语言     file@1 0.45
query-aware map  file@1 0.65
全量测试         1295 OK
```

结论：

```text
符号/索引/图已有基础设施
但规模小、跨库泛化差、自然语言查询弱
通用 reranker / 通用微调均不可行
```

---

## 1. 工作流总表

| ID | 工作流 | 目标 | 关键交付 | 验收指标 | 依赖 | 预估 | 状态 |
|---|---|---|---|---|---|---|---|
| W0 | 基准与门禁 | 冻结评测，不再边调边测 | 固定 dev/held-out、评测脚本、报告模板 | 每库 ≥20 条；dev/held-out 分离 | 无 | 3 天 | 待开始 |
| W1 | 扩库 | 2 → 10 个库，50k+ units | repo onboarding、license/secret、snapshot | 10 库；17.5k units；coverage 100% | W0 | 2–3 周 | 部分完成 |
| W2 | 建索引 | 符号/词法/图索引可扩展 | `code_symbols`、trigram、import/call 图 | 内部 import 解析 ≥70%；搜索 p95 <2s | W1 | 2 周 | 部分完成 |
| W3 | Repo Map | 查询/入口感知的文件选择 | query-aware/entrypoint-aware map | map file@1 ≥0.80 | W2 | 2 周 | 部分完成 |
| W4 | Hybrid 检索 | 符号+词法+向量+图 | 候选生成、文件级去重、上下文打包 | 0.85 未校准；见 CodeRAG-0.85-origin.md | W2/W3 | 3 周 | 部分完成 |
| W5 | 评测 | 跨库/跨文件可信评估 | per-library held-out、PR/body 集 | 分层指标 + 回归报告 | W0/W1 | 持续 | 部分完成（人工 body 0.35） |
| W6 | 条件性模型 | 只有真实日志才做 | 代码感知 reranker/embedding | 相对 W4 +5 点且 p95 <2s | W4/W5 + 1k 日志 | 另批 | 不启动 |

---

## 2. 分阶段验收

### W0 基准与门禁（3 天）

```text
每库 20 条 held-out
30% 跨文件
固定 split，不再用于调参
记录 file@1/@3/@5、symbol@1、MRR、P95
```

Gate：

```text
评测脚本可重复
dev/held-out 文件分离
不通过不得进入 W4 调参
```

### W1 扩库（2–3 周）

目标库：

```text
Python    Scanpy + 3 个生信/数据科学库
Nextflow  nf-core/rnaseq + 2 个 pipeline
R         2 个
合计      10 个
```

入库要求：

```text
license 记录
secret scan
generated/vendored 标记
commit snapshot + active
语言/文件类型统计
```

Gate：

```text
10 库
50k+ units
embedding coverage 100%
无 lib_default/临时路径
```

### W2 索引（2 周）

```text
code_symbols 全量/增量同步
trigram/大小写/前缀/正则
import/call 图
snapshot-scoped
```

Gate：

```text
内部 import 解析 ≥70%
全量重建 <30min（50k units）
增量 ingest 不重复解析未变文件
p95 search <2s
```

### W3 Repo Map（2 周）

```text
tree-sitter tags
file-level graph
query-aware seeds
entrypoint-aware 权重
token budget
```

Gate：

```text
map file@1 ≥0.80
map file@3 ≥0.95
不可只用 logging 单例证明
```

### W4 Hybrid 检索（3 周）

```text
symbol exact/prefix
trigram/FTS
embedding 仅作召回
file-level 去重
上下文打包（definition + imports + callers）
```

Gate：

```text
跨库 file@1 ≥0.85
跨库 file@3 ≥0.95
自然语言 hard set ≥0.70（阶段）
最终 ≥0.80
p95 <2s
```

### W5 评测（持续）

```text
per-library held-out
CodeRAG-Bench / RepoBench 子集（先核对 license）
cross-file 任务
回归报告
```

Gate：

```text
每次 PR 有指标变化
无 held-out 调参
```

### W6 条件性模型（不启动）

只有满足：

```text
W4 过门
真实 query 日志 ≥1,000
有 hard negatives
有独立 held-out
```

才评估：

```text
代码感知 reranker
code embedding 微调
```

否则：

```text
不训练
```

---

## 3. 两周 Sprint（建议立即执行）

| 天 | 任务 | 产出 |
|---|---|---|
| D1–2 | 选 4 个新库，license/secret 检查 | onboarding 清单 |
| D3–5 | ingest + active snapshot + coverage | 4 库可查 |
| D6–7 | 每库 20 条 held-out | 80 条评测 |
| D8–9 | 符号/import 图补齐 | edge audit |
| D10 | 基线报告 | file/symbol/P95 |
| D11–12 | 只做结构检索修复 | 不改模型 |
| D13–14 | 复盘 Go/No-Go | 是否进 W4 |

Sprint Gate：

```text
4 新库
20k+ units
coverage 100%
每库 file@1 有基线
不训练模型
```

---

## 4. 明确不做

```text
不继续手写 boost 权重
不用通用 bge-reranker
不在 <1k query 日志时微调
不把开发集当 held-out
不把 abstract-only 当全文证据
不降低 file@1/file@3 门槛
```

## 5. 风险与停止条件

| 风险 | 触发 | 动作 |
|---|---|---|
| 扩库后指标下降 | 新库 file@1 <0.6 | 停止扩库，先修跨库 |
| 索引不可扩展 | 50k units 重建 >2h | 先做分片/增量 |
| 延迟超标 | p95 >2s | 缓存/候选裁剪 |
| 标签不可信 | 多解/歧义 >20% | 重做 gold，不调参 |
| 数据 license | 无法确认 | 不入库 |

## 6. 结论

```text
计划核心不是“训模型”
是：
  扩库
  建符号/图索引
  做 query-aware repo map
  做 hybrid + 上下文
  用固定 held-out 验收
```

模型只在有真实日志后评估；当前不启动 W6。
