# CodeRAG 行业评测标准对照

> 日期：2026-11-15  
> 结论：没有通用“file@1 ≥0.85”；必须按任务选 benchmark 和指标  
> 目的：替换自造的 0.85 门槛

---

## 1. 先分清任务

| 任务 | 输入 | 输出 | 常见 benchmark |
|---|---|---|---|
| 函数级代码检索 | 自然语言 query | 函数/片段 | CodeSearchNet、CodeXGLUE、CoSQA |
| 多任务代码检索 | query | code | CoIR |
| 仓库级补全 | 上下文 | 下一段代码 | RepoBench |
| 仓库级 issue 修复 | issue | patch | SWE-bench |
| RAG 辅助生成 | query + 检索 | 生成代码 | CodeRAG-Bench |
| 通用 IR 方法 | query | doc | BEIR（方法参考） |

SciPal codeRAG 目前主要属于：

```text
函数/文件级代码检索
+ 仓库上下文选择
```

不是 SWE-bench 的 patch 生成。

## 2. 标准 benchmark 与指标

| Benchmark | 任务 | 主指标 | 说明 |
|---|---|---|---|
| CodeSearchNet | NL→function | MRR | 函数级，6 语言 |
| CodeXGLUE | code search | MRR | 代码检索子任务 |
| CoSQA | query→code | MRR / Acc@k | 代码问答检索 |
| CoIR | 多任务代码检索 | nDCG@10、Recall@100、MAP@100 | 代码 IR 综合 benchmark |
| RepoBench | 仓库级补全 | Exact Match / Edit Similarity | 不是纯检索指标 |
| SWE-bench | issue→patch | pass@1 | 端到端修复，不是检索 |
| CodeRAG-Bench | RAG→代码生成 | 任务相关（EM/pass 等） | 评估端到端，不是 file@1 |
| BEIR | 通用 IR | nDCG@10 | 方法论参考，不是代码专用 |

说明：

```text
不同 benchmark 的数据集/任务/指标不同
不能横向比较绝对分数
```

## 3. 没有“通用 0.85”

公开 benchmark 不会规定：

```text
file@1 >= 0.85 才算 codeRAG 合格
```

原因：

```text
任务不同
数据分布不同
query 难度不同
多解程度不同
```

0.85 是本项目自定愿望值，见 `CodeRAG-0.85-origin.md`。

## 4. SciPal 应采用什么

### 4.1 外部可比

优先级：

```text
1. CoIR 子集（license 允许）
2. CodeSearchNet / CoSQA 子集
3. 官方 test split
```

指标：

```text
nDCG@10
MRR@10
Recall@10 / Recall@100
MAP@10
```

### 4.2 仓库级

```text
RepoBench 子集（如果做补全）
或 SWE-bench 子集（如果做 issue 修复）
```

注意：

```text
RepoBench 的 EM/ES 不是检索指标
不能拿来当 file@1
```

### 4.3 本地 per-library

```text
每库 20 条 gold
同一套指标：nDCG@10 / MRR / Recall@k
报告置信区间
```

### 4.4 在线

```text
点击率
选择率
复制/插入率
follow-up 率
放弃率
```

## 5. 报告规范

```text
数据集/版本
split
指标@k
每库/每语言
均值 + 置信区间
baseline 对比
延迟 P50/P95
```

禁止：

```text
只报最好的库
只报开发集
事后改门槛
跨 benchmark 横比
```

## 6. 验收怎么定

不要一个万能阈值。用：

```text
A. 外部 benchmark：相对 published baseline / 同模型复现
B. 本地 gold：相对 baseline 提升 + 绝对值
C. 产品 SLO：延迟、abstain、错误成本
```

示例：

```text
CoIR 子集 nDCG@10 不低于 baseline
本地 per-library nDCG@10 提升 >=5%
P95 <2s
低置信度可 abstain
```

不是：

```text
file@1 >=0.85
```

## 7. 对当前结果的重新表述

不应说：

```text
file@1 0.35，离 0.85 差 0.5
```

应该说：

```text
真实 PR query 的 file@1 0.35
这是自建集，不是 CoIR/CodeSearchNet
需要按标准 benchmark 重测后，才能和公开结果比较
```

## 8. 结论

```text
行业标准 = benchmark + metric + split + baseline
不是单一 0.85
```

SciPal 下一步：

```text
选 CoIR/CodeSearchNet/CoSQA 子集
按官方指标复现 baseline
本地 per-library 同一套指标
再谈验收
```

## 9. 参考

- [CodeSearchNet](https://arxiv.org/abs/1909.09436)
- [CodeXGLUE](https://arxiv.org/abs/2102.04664)
- [CoIR](https://arxiv.org/abs/2407.02883)
- [RepoBench](https://arxiv.org/abs/2306.03091)
- [SWE-bench](https://arxiv.org/abs/2310.06770)
- [CodeRAG-Bench](https://aclanthology.org/2025.findings-naacl.176/)
- [BEIR](https://arxiv.org/abs/2104.08663)
