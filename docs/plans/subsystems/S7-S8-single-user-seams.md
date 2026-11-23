# S7 / S8 单用户设计切口

> 状态：设计决策，未实现。
> 定位：单机个人科研平台，S7 是“以假说为中心的证据工作台”，S8 是“按需实体对齐”。
> 多人协作：不实现，只留数据模型与权限边界。

## 1. 总原则

```text
单用户 → 自动收集 + 人工审阅 + 个人工作结论
多人   → 以后再加，不现在建
```

三条硬边界：

```text
自动收集只能产生 candidate
candidate 只有人工 accept 才进入 claim/evidence
hypothesis 状态只能人工设置
```

## 2. 当前阶段不做什么

```text
members / roles
reviewer assignment
consensus voting
评论/讨论线程
tenant quota
全库实体扫描
自动本体合并
自动假说判定
```

## 3. S7 数据模型

### 3.1 hypotheses

```text
hypothesis_id
workspace_id
owner_id
title
lifecycle_status     active | archived
visibility           private | workspace
current_version
created_at
updated_at
```

`lifecycle_status` 只表示是否活跃，不表示“支持/反对”。

### 3.2 hypothesis_versions

```text
version_id
hypothesis_id
version
statement
rationale
content_hash
created_by
created_at
```

规则：

```text
statement 不可变
编辑产生新 version
current_version 指向最新
```

### 3.3 hypothesis_mechanisms

```text
mechanism_id
hypothesis_id
label
description
created_at
```

例：

```text
TP5 aggregation
neuroinflammation
autophagy
prion-like spread
```

### 3.4 hypothesis_queries / search runs

```text
hypothesis_queries
  query_id
  hypothesis_id
  mechanism_id
  query_text
  filters_json         date_from/date_to/include_historical/citation_expansion
  created_by
  created_at

hypothesis_search_runs
  run_id
  query_id
  snapshot_id
  result_count
  started_at
  finished_at
```

### 3.5 hypothesis_candidates

```text
candidate_id
hypothesis_id
mechanism_id
paper_id
sentence_id
relation_proposed    supports | opposes | neutral
source               local | online | citation | manual
status               proposed | accepted | rejected | deferred
reviewed_by
reviewed_at
rationale
created_at
```

只有 `accepted` 才允许：

```text
link existing claim
or create a human-confirmed claim from sentence
```

### 3.6 hypothesis_claims

```text
hypothesis_id
claim_id
relation             supports | opposes | neutral
added_by
added_at
note
```

### 3.7 hypothesis_assessments

```text
assessment_id
hypothesis_id
assessor_id
scope                personal | consensus
status               working_supported
                     working_refuted
                     working_inconclusive
                     parked
rationale
based_on_version
created_at
```

当前只写：

```text
scope = personal
assessor_id = 当前用户
```

未来多人阶段再加 `scope = consensus`，不改主表。

### 3.8 hypothesis_events

```text
event_id
hypothesis_id
action               created | version | candidate_added
                     candidate_accepted | candidate_rejected
                     claim_linked | assessment
actor
note
created_at
```

### 3.9 hypothesis_side_checks

```text
check_id
hypothesis_id
source               dsh
status               proposed
note
created_at
```

只作为第二意见展示，不能改 assessment。

## 4. S7 工作流

```text
1. 用户创建 hypothesis + mechanisms
2. 系统生成查询
3. 本地/在线/引用链检索
4. 产出 candidate（不自动接受）
5. 用户逐条 accept/reject/defer
6. accepted -> claim/evidence
7. 系统统计 support/oppose/neutral 与 mechanism 覆盖
8. 用户写 personal_assessment
9. 用户手动 active/archived
```

### 例子

```text
Hypothesis:
TP5 是否影响神经退行性疾病？通过什么机制？

Mechanisms:
  aggregation
  neuroinflammation
  autophagy
  prion-like spread
```

覆盖面板：

```text
aggregation:        12 candidates / 5 accepted
neuroinflammation:  3 candidates / 0 accepted
autophagy:          0 candidates
```

系统只展示分布，不自动写：

```text
supported
```

## 5. “不一定最新”的检索口径

```text
date_from / date_to 可选
include_historical 默认 true
citation_expansion 向前/向后
seed_papers 可指定
排序可按 relevance / citation / mechanism coverage
不默认按最新时间
```

同时保留：

```text
旧证据
新证据
矛盾证据
未覆盖机制
```

## 6. S8 数据模型

### 6.1 ontology_sources

```text
source_id           GO | MeSH | NCBI_GENE
namespace
version
fetched_at
```

### 6.2 entity_mentions

```text
mention_id
workspace_id
paper_id
sentence_id
surface
normalized_surface
entity_type
created_at
```

### 6.3 entity_mappings

```text
mapping_id
mention_id
source_id
ontology_id
label
confidence
method               exact | alias | fuzzy | manual
status               proposed | confirmed | rejected
reviewed_by
reviewed_at
```

规则：

```text
一个 mention 可有多条 mapping
只有 confirmed 进入实体解析
ambiguous 保留多条
不自动合并
```

## 7. S8 工作流

```text
1. 用户对当前 hypothesis/claim 涉及的实体触发对齐
2. 外部 GO/MeSH/NCBI adapter 返回候选
3. 本地缓存候选
4. 用户 confirm/reject
5. confirmed 才参与后续实体解析
```

按需对齐：

```text
不扫 3300 篇全量
只处理当前证据涉及的实体
```

## 8. 多人扩展切口

现在就写进表：

```text
workspace_id
owner_id / assessor_id / reviewed_by
visibility
scope = personal | consensus
append-only events
```

未来只加：

```text
hypothesis_members
review_assignments
consensus_assessments
```

不改 `hypotheses` / `hypothesis_versions` / `hypothesis_claims`。

## 9. 非目标

```text
不做多人审批流
不做自动假说成立
不做自动证据接受
不做本体自动合并
不做全库实体抽取
不做独立 claim 账本
```

## 10. 后续

```text
先 B7 trace DB 决策/设计
S7/S8 等触发条件满足再实现
```

触发条件见 `S7-S8-activation-decision.md`。
