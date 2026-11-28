# B 计划表：外部 ID 与引用网络

> 阶段：B  
> 状态：已完成  
> 依赖：N3  
> 目标：补外部身份、references、citations；引用边带 source/provenance；不参与检索打分。

---

## 1. 决策

| 编号 | 决策 | 结论 |
|---|---|---|
| B-1 | 外部身份 | `paper_external_ids` |
| B-2 | 引用边 | `paper_citation_edges` 单表有向边 |
| B-3 | 来源 | source + provenance |
| B-4 | 未解析 | 保留 DOI/OpenAlex ID，不丢 |
| B-5 | 分数 | 不混入 relevance |
| B-6 | enrich | 手动触发，同步超时 |
| B-7 | 元数据 | 不覆盖 papers.title/doi |
| B-8 | 网络失败 | 本地旧数据不动 |

---

## 2. 表

```sql
CREATE TABLE paper_external_ids (
    paper_id text NOT NULL,
    source text NOT NULL,
    external_id text NOT NULL,
    confidence numeric NOT NULL DEFAULT 1.0,
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    fetched_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (paper_id, source, external_id)
);

CREATE INDEX idx_external_ids_lookup
    ON paper_external_ids(source, external_id);
```

```sql
CREATE TABLE paper_citation_edges (
    edge_id text PRIMARY KEY,
    src_paper_id text,
    dst_paper_id text,
    src_doi text,
    dst_doi text,
    src_external_source text,
    src_external_id text,
    dst_external_source text,
    dst_external_id text,
    dst_title text,
    dst_year text,
    source text NOT NULL,
    relation text NOT NULL DEFAULT 'cites',
    provenance jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_citation_edges_src
    ON paper_citation_edges(src_paper_id);
CREATE INDEX idx_citation_edges_dst
    ON paper_citation_edges(dst_paper_id);
```

---

## 3. 方向约定

```text
references:
  src_paper_id = 当前论文
  dst_*        = 被引论文

citations:
  src_*        = 引用者
  dst_paper_id = 当前论文
```

查询：

```text
GET /references -> WHERE src_paper_id = ?
GET /citations  -> WHERE dst_paper_id = ?
```

---

## 4. Enrichment

```text
paper DOI
  -> OpenAlex work
  -> store openalex id
  -> referenced_works
  -> resolve OpenAlex IDs -> DOI
  -> upsert edges
  -> openalex_cited_by
  -> upsert incoming edges
```

复用现有：

```text
services/search/metadata_sources.py
  openalex_work
  openalex_cited_by
  openalex_resolve_ids
  crossref_work（fallback references）
```

规则：

```text
source=openalex | crossref
provenance 记录 fetched_at / api
同一 paper/source/external_id 幂等
解析不到本地论文时 dst_paper_id=NULL
```

---

## 5. API

```text
GET  /api/papers/<id>/external-ids
POST /api/papers/<id>/enrich
GET  /api/papers/<id>/references
GET  /api/papers/<id>/citations
```

POST enrich 返回：

```json
{
  "paper_id": "...",
  "external_ids": 2,
  "references": 31,
  "citations": 12,
  "resolved_local": 4,
  "sources": ["openalex"]
}
```

---

## 6. 子任务

| 子任务 | 内容 | 产物 | 验收 |
|---|---|---|---|
| B0 | migrations | `deploy/sql/051_paper_citations.sql` | 表/索引 |
| B0.5 | projection | `services/papers/citations.py` | 写 cross_paper_index |
| B1 | external id service | `services/papers/external_ids.py` | upsert/list |
| B2 | citation edge service | `services/papers/citations.py` | refs/cites |
| B3 | enrichment service | `services/papers/enrich.py` | OpenAlex/Crossref |
| B4 | routes + tests | `routes/papers_actions.py` | 4 API |

---

## 7. 测试

```text
1. external id upsert 幂等
2. references 写入
3. citations 写入
4. 未解析 DOI 保留
5. 本地 DOI 能解析 dst_paper_id
6. 网络异常不抛 500
7. 重复 enrich 不重复边
8. 不修改 papers 行
```

---

## 8. B0 验收结果

```text
tables paper_external_ids / paper_citation_edges
indexes 3
check rejects edge without dst identifier
valid unresolved DOI edge ok
```

## 9. B0.5 验收结果

```text
edge with dst -> cross_paper_index 1
edge changed to unresolved -> projection 0
delete edge -> projection 0
```

## 10. B1 验收结果

```text
DOI normalized
upsert idempotent (rows=1)
resolve -> paper_import_8b2d5a83536d
missing paper rejected
```

## 11. B2 验收结果

```text
resolve deterministic
refs=1 cites=1
duplicate DOI -> one canonical choice
```

## 12. B3 验收结果

```text
real OpenAlex
external ids 2
references 69
citations 0
errors 0
rerun references 69 (idempotent)
```

## 13. B4 验收结果

```text
4 tests passed
GET external-ids 200/2
GET references 200/69
GET citations 200/0
POST enrich 200 ok=true
```

## 14. 不在 B

```text
Semantic Scholar 全量
citation context
citation graph UI
related works
BibTeX/RIS 导出
LLM 摘要
```
