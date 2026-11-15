# CodeRAG C2：跨快照、源卫生、JS/TS 与 held-out

> 日期：2026-11-15  
> 状态：C2 完成（resolver 覆盖与 s11/s12 仍是已知缺口）  
> 结论：跨 snapshot 复用、secret/license、JS/TS、snapshot-scoped trace、20 条 held-out 通过

---

## 1. 跨 snapshot 复用

新 commit 生成新 snapshot 时：

```text
content_hash 未变
  -> copy file + units + edges + embeddings 到新 snapshot
变更文件
  -> 只重解析该文件
消失文件
  -> 不进入新 snapshot
```

验证：

```text
commit1: files=2 units=2 copied=0
commit2 (改 b.py): files=2 units=2 copied=1
active snapshot 切换到 commit2
```

`--full` 仍可强制全量。

## 2. secret / license

```text
secret scan:
  private key / AWS / GitHub / Slack / JWT / assigned secret
  -> 命中文件跳过，不入 code_units
license:
  LICENSE/COPYING -> MIT/Apache/BSD/GPL/MPL
generated/vendored:
  path 规则写入 is_generated/is_vendored
```

验证：

```text
LICENSE=MIT
secret.py -> secrets_skipped=1
a.py -> units=1
```

## 3. JS / TypeScript

```text
tree-sitter-javascript
tree-sitter-typescript
function / class / method / interface / type / arrow function
import -> unresolved import edge
```

支持：

```text
.js .jsx .mjs .cjs .ts .tsx
```

## 4. trace 性能/正确性

```text
先定位 start unit 的 snapshot
只查该 snapshot 的 edges
SQL JOIN units 过滤
LIMIT 20000
seen_edges 去重，避免 O(n^2)
```

## 5. 20 条 held-out

```text
cases         20
file_hit@1    0.90
file_hit@3    0.95
file_hit@5    1.00
symbol_hit@1  0.80
symbol_hit@5  1.00
MRR           0.9375
nDCG@10       0.9531
P50           704ms
```

失败样本：

```text
s11 read 10x mtx directory       file rank 4
s12 read visium spatial data     file rank 2
```

这两个是 readwrite 大类查询，仍是 C3 的检索质量项，不降低门槛。

结果：

```text
eval/code_rag_stack/e3_20_result.json
```

## 6. 剩余

```text
s11/s12 的 read/format 查询
Python call resolver 仍低覆盖
trace 邻接 SQL 仍可进一步下推
```

## 7. 文件

```text
code_rag/ingest.py
code_rag/parsers.py
code_rag/source_meta.py
code_rag/trace.py
code_rag/ranking.py
code_rag/search.py
tests/test_code_rag_source_meta.py
tests/test_code_rag_js_parser.py
```
