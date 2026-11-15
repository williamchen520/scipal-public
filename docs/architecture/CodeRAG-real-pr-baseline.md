# CodeRAG 真实 PR query 基线

> 日期：2026-11-15  
> 状态：0.35 file@1；未过门  
> 结论：真实 PR 标题比符号 smoke 难得多，不能拿 smoke 当质量

---

## 1. 数据集

来源：

```text
10 个库的 GitHub closed PR
标题作为 query
PR 改动且当前 active snapshot 存在的代码文件作为 expected_paths
```

规模：

```text
20 条 = 10 库 × 2
```

文件：

```text
eval/code_rag_stack/pr_real_20.json
```

## 2. Alternative paths

一个 PR 可能改多个文件。  
只认一个 expected path 不公平，所以：

```text
expected_paths = PR 改动的所有现存代码文件
file_rank = 最早命中的路径排名
```

## 3. 结果

```text
file@1 0.35
file@3 0.45
```

对比：

```text
R/NF symbol-smoke      1.00
Python docstring       0.30–0.50
Python 手工 20         0.50
真实 PR 20             0.35
```

## 4. 失败原因

```text
PR 标题是实现/修复描述
不是“找某个符号”
同一个 PR 可能改多个文件
标题里的术语不一定出现在代码
```

例子：

```text
“fix: allow ingest to handle older anndata”
-> src/scanpy/tools/_ingest.py
```

这类 query 更接近真实开发任务，但检索难度高。

## 5. 结论

```text
真实 PR 集 0.35 才是当前可信的“自然 query”信号
不能用 symbol-smoke 的 1.0 代表 codeRAG 质量
不扩 100 库
```

## 6. 下一步

```text
1. 不只标题，取 PR body/issue body 的第一段
2. 人工抽检 20 条，去掉“template update”类噪声
3. 固定 held-out 后再调
4. 不做模型微调
```

## 7. 文件

```text
eval/code_rag_stack/build_pr_cases.py
eval/code_rag_stack/per_library_eval.py
eval/code_rag_stack/pr_real_20.json
eval/code_rag_stack/pr_real_20_result.json
```
