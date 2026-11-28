# CodeRAG PR body 真实 query 基线

> 日期：2026-11-15  
> 状态：0.45 file@1；未过门  
> 结论：真实 PR body 比标题略好，但仍远低于符号 smoke

---

## 1. 数据

```text
10 库 × 2 PR
query = PR body 中最技术的一段
expected_paths = PR 改动且当前 snapshot 存在的代码文件
```

不是直接取第一段：

```text
第一段常是 checklist / AI 声明 / close issue
-> 先过滤，再选含代码/技术词的一段
```

文件：

```text
eval/code_rag_stack/pr_body_20.json
```

## 2. 结果

| 数据集 | file@1 | file@3 |
|---|---|---|
| PR 标题 | 0.35 | 0.45 |
| PR body（第一段） | 0.25 | 0.30 |
| PR body（清洗后） | **0.45** | **0.60** |

## 3. 对比

```text
R/NF symbol-smoke    1.00
Python 手工          0.50
PR body 清洗后       0.45
PR 标题              0.35
```

## 4. 失败原因

```text
PR body 仍含 issue 链接、测试说明、模板残留
query 是“修复描述”，不是“找函数”
expected_paths 仍可能不是唯一合理文件
```

## 5. 判断

```text
0.45 是当前最接近真实开发的 query 基线
仍低于 0.85
不扩 100 库
不微调
```

## 6. 下一步

```text
1. 人工抽检 20 条 body query
2. 允许 alternative paths 后重算
3. 用 issue body（不是 PR）补一组
4. 固定新 held-out 后再调
```

## 7. 文件

```text
eval/code_rag_stack/build_pr_cases.py
eval/code_rag_stack/per_library_eval.py
eval/code_rag_stack/pr_body_20.json
eval/code_rag_stack/pr_body_20_result.json
```
