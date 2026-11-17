# P3 论文工作底稿：CodeRAG 证据约束代码实现

> 日期：2026-11-17  
> 状态：benchmark 设计，未跑规模实验  
> 目标：arXiv 预印本 / 代码智能系统论文

---

## 1. 暂定标题

```text
Evidence-Grounded Code Implementation:
Proposal, Approval and Sandboxed Verification for Scientific Repositories
```

---

## 2. 研究问题

RQ1：

```text
带检索证据的代码 proposal，是否比无证据 LLM 生成更容易被接受？
```

RQ2：

```text
静态校验 + 人工审批 + sandbox 执行，是否能降低“看起来对但跑不通”的比例？
```

RQ3：

```text
失败主要来自检索、生成、patch 应用，还是环境/依赖？
```

---

## 3. 当前系统

```text
code search / context / answer
implement proposal（files + citations + ast）
client-side apply（人工审批）
sandbox worker（Docker，network none）
execution_events + stats
```

已有但还不是 benchmark：

```text
example_norm.py 583 chars
citations=["E1"]
sandbox 1 test passed
```

---

## 4. 任务集设计

```text
T1 代码检索：找实现/调用点
T2 小函数新增：新文件 + 单测
T3 现有函数修改：patch 到目标文件
T4 bug fix：给定失败测试
T5 跨文件重构：多文件 patch
```

每个任务记录：

```text
repo snapshot
target paths
expected behavior
test command
allowed dependencies
gold patch（可选）
```

---

## 5. 指标

```text
proposal validity（ast / path / citation）
patch apply rate
test pass rate
human acceptance
citation correctness
sandbox violation rate
latency
failure type
```

失败分类：

```text
retrieval_miss
wrong_file
syntax_error
logic_error
dependency_missing
test_wrong
sandbox_env
```

---

## 6. 对照

```text
B1 无检索 LLM
B2 检索 + 直接回答（不生成 patch）
B3 检索 + proposal（无 sandbox）
Ours 检索 + proposal + 审批 + sandbox
```

---

## 7. 不能声称

```text
不能说能自动改生产代码
不能说 sandbox 等于科学正确
不能说已解决代码生成
不能说一个 example 就是 benchmark
```

可以声称：

```text
proposal 可审计
apply 可审批
sandbox 可复现
失败可分类
```

---

## 8. 论文结构

```text
1 Introduction
2 Related Work: code RAG, code agents, sandboxing
3 System
4 Benchmark
5 Experiments
6 Failure Analysis
7 Limitations
8 Conclusion
```

---

## 9. 风险

```text
任务集小
依赖环境重
测试质量决定结论
sandbox 镜像与真实项目不一致
科学代码正确性不能只靠单测
```

---

## 10. 一句话

```text
P3 的核心不是“能生成代码”
而是“生成的代码是否被证据约束、被人批准、被沙箱验证”
```

## 11. 最小任务夹具（2026-11-17）

```text
eval/fixtures/tiny_py_repo
eval/code_rag_tasks.jsonl
scripts/check_code_rag_tasks.py
```

3 个 seed task：

```text
tiny-001  新增 mul + 测试
tiny-002  给 add 加 docstring
tiny-003  增加负数边界测试
```

schema：

```json
{
  "task_id": "...",
  "repo": "...",
  "task": "...",
  "target_paths": ["..."],
  "test_module": "...",
  "tags": ["..."]
}
```

校验：

```bash
python scripts/check_code_rag_tasks.py
```

边界：

```text
这是 fixture，不是 benchmark 结果
没有 gold patch
没有模型生成
```
