# 实验记录：B 引用网络

> 日期：2026-11-14  
> 范围：B0–B4  
> 状态：通过  
> 结论：外部身份、references、citations、OpenAlex enrichment、图投影可用

---

## 1. 数据

```text
paper_external_ids
paper_citation_edges
cross_paper_index（投影）
```

方向：

```text
references -> src=当前
citations  -> dst=当前
```

## 2. API

```text
GET  /api/papers/<id>/external-ids
POST /api/papers/<id>/enrich
GET  /api/papers/<id>/references
GET  /api/papers/<id>/citations
```

## 3. 真实 enrichment

```text
paper_import_8b2d5a83536d

external_ids  2
references    69
citations     0
errors        0

GET external-ids 200 / 2
GET references   200 / 69
GET citations    200 / 0
POST enrich      200 / ok=true / 69
```

重复 enrich：

```text
references 69 -> 69
```

## 4. 图投影

```text
edge with src+dst -> cross_paper_index 1
edge unresolved   -> 投影删除
delete edge       -> 投影删除
```

## 5. 本地解析

```text
dst_doi -> papers.doi
dst_external_id -> paper_external_ids
duplicate DOI 选 duplicate_of IS NULL，再 paper_id
```

## 6. 测试

```text
test_paper_citations 4 passed
  external id idempotent
  enrich edges + queries
  enrich idempotent
  network failure no raise
```

## 7. 边界

```text
不覆盖 papers 元数据
citation count 不进入 relevance
未解析边保留
网络失败不破坏本地
```

## 8. 结论

```text
B 完成：
  外部身份可用
  引用双向查询可用
  OpenAlex enrichment 可用
  cross_paper_index 有投影
```
