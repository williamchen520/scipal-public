# Held-out 独立复核包（bm25_map / offset 40）

> 日期：2026-11-16  
> 目的：让非 owner 的 reviewer 独立复核，不再由实现者自证  
> 状态：待独立 reviewer

---

## 1. 复核对象

```text
spec id: coderag-bm25-map-holdout40-2026-11-16
spec hash: facf02b0f314cfadf1eb2e6252c0a68b707f0173fd153b549e595d5204244caa
sample: 179
split: offset 40
```

## 2. 预先声明的决策规则

```text
candidate file@1 >= baseline
报告 paired bootstrap 95% CI
不因结果修改 spec
不使用绝对阈值
```

## 3. 文件

```text
eval/specs/coderag-bm25-map-holdout40.json
eval/specs/coderag-bm25-map-holdout40.sha256
eval/code_rag_stack/per_library_holdout_40.json
eval/code_rag_stack/per_library_holdout_40_bm25.json
eval/code_rag_stack/per_library_holdout_40_bm25_map.json
eval/code_rag_stack/eval_holdout40_result.json
```

## 4. 复核命令

```text
python -m eval.eval_spec eval/specs/coderag-bm25-map-holdout40.json --hash
```

应输出：

```text
EVAL_SPEC_OK
sha256=facf02b0...
```

复跑：

```text
python -m eval.code_rag_stack.per_library_eval \
  --backend bm25 \
  --cases eval/code_rag_stack/per_library_holdout_40.json \
  --output /tmp/review_bm25.json

python -m eval.code_rag_stack.per_library_eval \
  --backend bm25_map \
  --cases eval/code_rag_stack/per_library_holdout_40.json \
  --output /tmp/review_bm25_map.json
```

## 5. 预期结果

```text
BM25       file@1 0.6872
bm25_map   file@1 0.8212
delta      +0.1341
95% CI     [0.0726, 0.2011]
```

## 6. Reviewer 检查表

```text
[ ] spec hash 与记录一致
[ ] 179 条 cases 未参与调参
[ ] baseline/candidate 使用同一 cases
[ ] 指标定义是 file@1
[ ] CI 不含 0
[ ] 没有看到结果后改 spec
[ ] 结论只写“10 库 / 179 条”
```

## 7. 冲突声明

```text
owner: Chenwei
reviewer: 必须不是 owner
```

当前状态：

```text
pending independent review
```

## 8. 复核结论模板

```text
REVIEW: APPROVE / REJECT
reviewer:
date:
spec_hash:
reproduced_file@1:
ci:
notes:
```
