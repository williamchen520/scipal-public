# 方案表：在线命中自动本地化（双轨制）

> 日期：2026-11-14  
> 状态：已完成  
> 依赖：ImportSession / N1 Review / N2 Watch / H1–H4 / U1 Worker  
> 决策：在线轨只做候选；命中后自动入本地库；自动入库只到 draft，不自动 publish

---

## 1. 目标

```text
本地轨：canonical evidence，已建句、可审查、可发布
在线轨：实时发现 + 自动本地化

在线命中
  -> candidate
  -> 自动抓取 OA 全文（JATS/HTML/MD/PDF）
  -> ImportSession(origin=online)
  -> parse / quality
  -> paper draft
  -> 人工 review
  -> publish
```

---

## 2. 不可破坏的边界

| 编号 | 规则 |
|---|---|
| D-1 | 在线结果先入 candidate，不直接写 canonical |
| D-2 | 在线/本地不合并 relevance score |
| D-3 | 自动入库只到 draft，不自动 publish |
| D-4 | 在线证据只到 abstract 级 |
| D-5 | 没有 OA 全文时，允许 abstract-only paper |
| D-6 | 不绕过付费墙，不抓非 OA |
| D-7 | 同一 DOI/PMID/PMCID 不重复建 paper |
| D-8 | 已 published 的 paper 被全文升级时，必须回到 draft |
| D-9 | 所有在线数据带 source / fetched_at / TTL / provenance |
| D-10 | 查询默认不保存明文，只存 query_hash |

---

## 3. 在线命中策略

默认：

```text
每次 query 自动入库 top 3
用户点击的命中优先入库
每个 source 有日预算
同一身份只入一次
非 OA 不入
```

环境变量：

```text
SCIPAL_ONLINE_INGEST_TOP_N=3
SCIPAL_ONLINE_INGEST_DAILY=50
SCIPAL_ONLINE_INGEST_ENABLED=1
```

“命中”不是“所有返回结果”。  
否则搜索会变成爬虫。

---

## 4. 格式解析

| 格式 | 来源 | 处理 |
|---|---|---|
| JATS XML | PMC / Europe PMC | 现有 paper lane |
| HTML | 出版社 OA / PMC | H1/H2 adapter + quality gate |
| Markdown | preprint / repository | **新增 MD paper parser** |
| PDF | OA PDF | pymupdf-fast，复杂版式 Docling |
| unknown | 其他 | 只留 candidate，不建 paper |

格式选择：

```text
JATS > HTML > MD > PDF
```

同一论文多格式：

```text
选保真度最高
记录所有 source
不重复建 paper
```

### Markdown parser

新增：

```text
services/papers/md_parser.py
  front matter -> title/doi/authors
  headings -> sections
  blank-line blocks -> paragraphs
  inline citations 保留
```

---

## 5. 数据模型

### online_search_runs

```text
run_id
query_hash
source
status
fetched_at
expires_at
counts_json
```

不保存明文 query。

### online_candidates

```text
candidate_id
run_id
source
external_id
doi / pmid / pmcid
title
abstract
authors
year
journal
url
oa_status
has_fulltext
best_format
local_paper_id
ingest_status
ingest_error
fetched_at
expires_at
provenance
```

状态：

```text
queued
fetching
staged
parsed
draft
failed
skipped
```

### papers

已有：

```text
acquisition = fulltext | abstract
```

新增约束：

```text
abstract-only paper:
  total_paragraphs=0
  no sentences
  evidence_level=abstract
```

### import_sessions.origin

新增：

```text
online
```

---

## 6. 自动入库流程

```text
search(query, online=true)
  -> online results
  -> dedupe local
  -> persist candidates
  -> enqueue top 3
  -> return immediately

online worker
  -> claim candidate
  -> resolve OA format
  -> fetch bytes
  -> content hash
  -> stage
  -> create ImportSession(origin=online)
  -> process import
  -> candidate.local_paper_id
  -> candidate.ingest_status=draft
```

失败：

```text
retry
  -> fetch failed
  -> parse failed
  -> quality failed

最终 failed；candidate 仍在
```

---

## 7. Abstract-only fallback

没有 OA 全文：

```text
create paper
  acquisition=abstract
  parse_engine=online_metadata
  total_paragraphs=0
  no sentences

create paper_sources
create external IDs
create review draft
```

搜索可返回这个 paper，但：

```text
evidence_level=abstract
不能产生 sentence_id
不能当 fulltext evidence
```

后续拿到全文：

```text
same paper_id 升级
  abstract -> fulltext
  build sentences
  保留 external IDs/source
  review 回到 draft
```

---

## 8. 搜索返回

```json
{
  "local": {
    "papers": [],
    "evidence": []
  },
  "online": {
    "candidates": [],
    "sources": [],
    "freshness": "...",
    "coverage": "partial"
  },
  "coverage": {
    "local_sufficient": false,
    "gaps": []
  }
}
```

禁止：

```text
把 local score 和 online score 排序成一个列表
```

兼容：

```text
papers 旧字段可保留，但只代表 local
online_papers 明确标注
```

---

## 9. 阶段表

| 阶段 | 目标 | 状态 | 验收 |
|---|---|---|---|
| D0 | 搜索响应拆 local/online bucket | done | 不再跨源排序 |
| D1 | online_runs / candidates + origin=online | done | 迁移/幂等 |
| D2 | 格式 resolver + Markdown parser | done | JATS/HTML/MD/PDF |
| D3 | 自动入库队列/worker | done | top3 异步 |
| D4 | abstract fallback + 全文升级 | done | 同 paper_id 升级 |
| D5 | 搜索/前端双轨展示 | done | 本地/在线分栏 |
| D6 | 测试/验收 | done | 无跨源分数/不自动发布 |

---

## 10. 测试

```text
1. local/online 分数不合并
2. candidate 幂等
3. top N 限制
4. JATS/HTML/MD/PDF 各一条
5. non-OA 不抓
6. abstract-only 无 sentences
7. abstract -> fulltext 升级同 paper_id
8. 升级后 review 回到 draft
9. 自动入库不 publish
10. 网络失败 candidate failed，不阻塞 search
```

---

## 11. 不在本方案

```text
所有搜索命中全量抓取
付费墙绕过
自动 publish
在线摘要当 fulltext
跨源分数合并
无上限爬虫
```

---

## 12. D0 验收结果

```text
local_bucket / online_bucket
papers = local only
no cross-source sort
test_search_buckets 1 passed
```

## 13. D1 验收结果

```text
online_search_runs
online_candidates
origin=online
upsert idempotent
status preserved
test 3 passed
```

## 14. D2 验收结果

```text
format priority JATS>HTML>MD>PDF
md parser + registry + router
paper_import_1751b825f4d1
6 paragraphs / 13 sentences
```

## 15. D3 验收结果

```text
candidate -> fetch -> stage -> ImportSession
status draft
paper_import_a204bdb34cd6
177 paragraphs
review draft
test 4 passed
```

## 16. D4 验收结果

```text
abstract-only no sentences
paper_id_override persisted
fulltext upgrade same paper_id
review reset draft
6 tests passed
```

## 17. D5 验收结果

```text
local/online buckets
search auto-enqueue top N
frontend/search.html 200
bridge 2 tests
```

## 18. D6 验收结果

```text
23 tests passed
291 routes
1 real candidate draft
no abstract published
no abstract sentences
```

## 19. 执行顺序

```text
D0 -> D1 -> D2 -> D3 -> D4 -> D5 -> D6
```
