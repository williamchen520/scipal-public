# 实验记录：D4 abstract fallback 与全文升级

> 日期：2026-11-14  
> 状态：通过  
> 结论：无全文可入 abstract-only；后续全文复用同一 paper_id 升级，review 回到 draft

---

## 1. abstract-only

无 URL / 无 OA 全文时：

```text
papers.acquisition = abstract
parse_engine = online_metadata
total_paragraphs = 0
no sentences
paper_reviews = draft
```

验证：

```text
paper_online_fea5742dcf26
acquisition abstract
paragraphs 0
sentences 0
review draft
```

## 2. 全文升级

后续同一 candidate 补全文：

```text
local_paper_id = paper_online_fea...
  -> ImportSession paper_id_override
  -> build_paper 同 paper_id
  -> acquisition fulltext
  -> sentences build
  -> review reset draft
```

`paper_id_override` 通过：

```text
deploy/sql/053_import_paper_override.sql
import_items.paper_id_override
```

持久化，worker 重启后仍有效。

## 3. 修复的 bug

第一次升级时 override 没持久化，导致新建了 `paper_import_...`。  
补列后重跑：

```text
paper_online_92d48209fea8
acquisition fulltext
paragraphs 177
sentences 691
review draft
```

同一个 paper_id，没有新建重复论文。

## 4. 测试

```text
test_online_abstract
  abstract-only no sentences
  fulltext upgrade same paper_id
  review draft
  paper_id_override

test_online_ingest
  no URL -> abstract
  fetch/stage/build

6 passed
```

## 5. 边界

```text
abstract paper 不能产生 sentence evidence
全文升级必须重新 review
不自动 publish
```

## 6. 结论

```text
D4 完成
下一步 D5 双轨展示
```
