# 审计优先的检索：原则与契约

> 日期：2026-11-17  
> 状态：Audit Record v1 契约 / 未挂默认路由  
> 目的：把“调参提召回”转成“每次检索都可审计”

---

## 1. 讨论收敛

### 1.1 基座召回不低

S1 aligned gold：

```text
dev      Recall@10 0.7333
held_out Recall@10 0.8500
```

所以：

```text
基座不是主要瓶颈
继续靠反馈调参提召回，边际收益低
```

### 1.2 反馈 / BO 是灵活性，不是审计替代

```text
反馈 / BO 改的是策略
审计要求的是证据链
```

不能因为：

```text
nDCG 更高
recall 更高
```

就取消：

```text
来源
页码
版本
claim -> evidence
缺失证据
回滚
```

### 1.3 两类退化

```text
第一层：曝光偏差
  只反馈被看见的结果
  没召回的永远没有反馈

第二层：锚点缺失
  宽泛题没有唯一 gold
  排序在多个有效证据之间移动
  指标却按单句 gold 判好坏
```

### 1.4 人工分类不能扩展

```text
20 题可以
200 题勉强
2000 题不可维护
```

所以：

```text
20–50 条人工标签只用于校准
生产审计靠自动 Audit Record + 异常队列
```

---

## 2. 硬约束 vs 软目标

```text
软目标：
  nDCG
  recall
  latency
  noise rate

硬约束：
  每次检索有 audit record
  每条证据有 provenance
  每条 claim 有 evidence
  配置有版本
  可回滚
  缺失/不确定显式报告
```

优化器只能在可行域内优化软目标。

---

## 3. Audit Record v1

代码：

```text
services/audit/retrieval_audit.py
```

字段：

```text
schema_version
audit_id
created_at
query
retrieval
  config_id / trace_id / snapshot_id
  backend / evidence_count / unique_papers
evidence[]
  paper_id / para_id / sentence_id
  page / bbox / text
coverage
  status: covered | partial | empty
  provenance_complete
  missing_provenance
  facets
  facet_coverage: not_computed
```

状态：

```text
covered  有证据且 paper_id + sentence_id 齐全
partial  有证据但 provenance 不完整
empty    没有证据
```

---

## 4. P1：可选返回 audit

```text
POST /api/evidence/search {"query":"...","audit":true}
GET  /api/evidence/search?query=...&audit=1
```

默认：

```text
audit=false
响应结构不变
```

审计配置：

```text
SCIPAL_RETRIEVAL_CONFIG_ID
```

仍未做：

```text
没有自动 facet 覆盖
没有 claim -> evidence 映射
没有审计队列/UI
没有替代现有 eval
```

这是契约，不是完整审计系统。

---

## 5. 下一步

```text
P1  evidence/search?audit=1 可选返回 audit
P2  全量 provenance 校验
P3  facet / claim coverage
P4  审计异常队列
P5  反馈/BO 候选必须通过 audit 硬约束
```

---

## 6. 一句话

```text
反馈让系统更会找
审计让系统不能乱说
优化只能发生在“不破坏证据链”的可行域里
```

## 7. P2：默认审计与全量 provenance

```text
SCIPAL_EVIDENCE_AUDIT=on
```

行为：

```text
未传 audit -> 自动带 audit
audit=false -> 显式关闭
SCIPAL_EVIDENCE_AUDIT=required -> provenance 不完整返回 503
```

provenance 最低要求：

```text
paper_id
para_id
sentence_id
```

page/bbox 可以缺失，但会保留字段。

## 8. P3：facet coverage（词项基线）

```text
query -> 词项 facets（去停用词）
evidence text -> 词项是否出现
coverage.facet_status:
  covered / partial / uncovered / not_computed
coverage.facet_details:
  [{facet, covered}]
```

边界：

```text
这是 lexical facet baseline
不是语义 facet 分解
不是 claim -> evidence
claim_coverage = not_computed
```

配置版本：

```text
SCIPAL_RETRIEVAL_CONFIG_ID=baseline-v1
```

进入 audit.retrieval.config_id。

## 9. P4：claim audit

```text
services/audit/claim_audit.py
```

只做结构检查：

```text
split_claims
每条 claim 是否有 [P1]/[F2]/[T3] 引用
unknown_citations（来自 verification）
verification_ok
grounding 原样透传
```

状态：

```text
covered      所有 claim 有引用
partial      部分 claim 有引用
uncovered    没有 claim 有引用
not_computed 没有可检查的 claim
```

启用：

```text
SCIPAL_CLAIM_AUDIT=on
```

边界：

```text
不判断证据是否语义支持 claim
语义检查仍由 grounding / semantic_grounding / LLM grounding 负责
```

## 10. 真实 QA 审计结果（2026-11-17）

```text
question: How many neurons does the mouse brain contain?
answer_len: 2339
claim_status: covered
claims: 7
cited: 7
citation_coverage: 1.0
verification_ok: false
```

解释：

```text
每条 claim 都有 citation
不等于 citation 真的支持 claim
```

所以必须同时看：

```text
claim_audit.citation_coverage
claim_audit.verification_ok
grounding
```

不能只看 coverage 就宣布“可审计通过”。

## 11. P5：审计异常队列

```text
services/audit/queue.py
SCIPAL_AUDIT_QUEUE_PATH=logs/audit-queue.jsonl
```

入队条件：

```text
facet_partial / facet_uncovered
no_evidence
provenance_incomplete
claim_partial / claim_uncovered
unknown_citations
verification_failed
```

不存：

```text
完整回答
完整证据文本
```

查看：

```bash
python scripts/audit_queue.py --limit 50
```

边界：

```text
只写本地 JSONL
无 UI
无自动分派
```

## 12. 真实队列结果（2026-11-17）

QA：

```text
claims: 3
cited: 2
claim_status: partial
verification_ok: false
```

入队：

```text
source: qa
reasons: ["claim_partial", "verification_failed"]
```

查看：

```bash
SCIPAL_AUDIT_QUEUE_PATH=artifacts/audit-queue.jsonl python scripts/audit_queue.py
```

注意：

```text
容器内 queue 与宿主机 logs/ 不是同一文件
docker cp 后要显式指定 SCIPAL_AUDIT_QUEUE_PATH
```

## 13. 审计队列 UI

```text
GET  /api/audit/queue?limit=100
POST /api/audit/queue/<queue_id>
     {"status":"reviewed"|"dismissed","note":"..."}
```

页面：

```text
frontend/audit.html
  检索审计异常
```

操作：

```text
reviewed   已复核
dismissed  忽略
```

边界：

```text
UI 只读 + 人工标记
不能改检索参数
不能改审计原因
不能删除事件
```

## 14. 审计 UI 实测（2026-11-17）

```text
/audit.html contains audit-queue
GET /api/audit/queue -> 1 event
POST /api/audit/queue/<id> reviewed -> 200
GET again -> status=reviewed
```

结论：

```text
审计队列 UI/API 可用
人工标记可回写
```
