# CodeRAG P2：query-aware repo map

> 日期：2026-11-15  
> 状态：部分完成；检索质量仍未过门  
> 结论：alias 表可审计；跨库检索 0.80、跨文件 map 0.65，均未过门

---

## 1. 改动

```text
build_repomap(query=...)
-> 用 query 生成文件 seed
-> personalized PageRank
-> 仍受 token budget 限制
```

API：

```text
GET /libraries/<id>/map?query=...&max_tokens=...
```

## 2. 验证

```text
query=logging
  -> src/scanpy/logging.py

query=quality control fastq
  -> modules/nf-core/cat/fastq/main.nf
```

第二个没有选到 FASTQC，说明：

```text
FASTQC 的缩写/别名没有进入 seed
query-aware map 只解决“查询词能命中符号/路径”的情况
```

## 3. 仍未做

```text
代码感知 reranker（通用 reranker 已否决）
跨文件 held-out gold
FASTQC/QC 等领域缩写词典
```

## 4. 结论

```text
P2 只完成 query-aware repo map
不宣称 file@1 提升
不把 logging 单例当质量验收
```

## 5. 可审计 alias 表

```text
code_rag/aliases.json
  version / reviewed
  phrase / aliases / reason / source
```

示例：

```text
quality control -> qc, fastqc
principal component -> pca
uniform manifold -> umap
```

验证：

```text
quality control fastq -> FASTQC
```

## 6. 跨文件 repo-map 评测

```text
crossfile_20
file_hit@1 0.65
file_hit@3 0.90
```

结论：

```text
query-aware map 仍不够
不能拿 logging 单例当质量通过
```

## 7. 跨库检索

```text
alias 前 0.75
alias 后 0.80
仍未达 0.85
```

## 8. 下一步

```text
先补领域缩写/符号别名（可审计表）
再做跨文件 held-out
最后才考虑训练 reranker
```
