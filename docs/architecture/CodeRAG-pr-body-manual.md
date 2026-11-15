# CodeRAG PR body 人工 held-out

> 日期：2026-11-15  
> 状态：0.35 file@1；未过门  
> 结论：人工技术描述比自动清洗更难；不再靠造 eval 提升数字

---

## 1. 数据

从 50 个 PR body 候选中人工挑选 20 条：

```text
剔除：
  checklist / AI 声明 / close issue / template update
保留：
  技术描述 + 变更文件 labels
```

文件：

```text
eval/code_rag_stack/pr_body_manual_20.json
```

## 2. 结果

```text
file@1 0.35
file@3 0.55
```

对比：

| 数据集 | file@1 |
|---|---|
| PR 标题 | 0.35 |
| PR body 自动清洗 | 0.45 |
| PR body 人工 | **0.35** |
| Python 手工 | 0.50 |
| symbol-smoke | 1.00 |

## 3. 为什么人工更低

```text
人工保留了真正的技术描述
自动清洗更容易选到“含函数名/路径”的段落
```

所以 0.35 更接近真实开发 query。

## 4. 失败类型

```text
query 是“修复/行为描述”
expected 是某个实现文件
同一 PR 可改多个文件
自然语言与符号没有唯一映射
```

## 5. 判断

```text
CodeRAG 真实 query 基线 0.35–0.45
离 0.85 很远
不扩 100 库
不微调
不再通过造 eval 提数字
```

## 6. 下一步

```text
要么接受 codeRAG 为实验功能
要么做真正的 query 日志/人工 gold + 代码感知模型
不要继续调权重
```

## 7. 文件

```text
eval/code_rag_stack/pr_body_manual_20.json
eval/code_rag_stack/pr_body_manual_20_result.json
```
