# CodeRAG 代码实现能力计划（L6.1）

> 日期：2026-11-17  
> 状态：L6.1 proposal API 完成  
> 原则：只生成 proposal，不写盘、不执行、不自动 apply

---

## 1. 分层

```text
L6.1 生成 proposal      本次
L6.2 静态校验           本次内
L7   沙箱执行           暂缓
```

---

## 2. API

```text
POST /api/code/libraries/<id>/implement
{
  "task": "add normalize helper",
  "target_paths": ["src/a.py"],
  "top_k": 5
}
```

返回：

```json
{
  "proposal_id": "prop_...",
  "status": "proposed",
  "task": "...",
  "summary": "...",
  "files": [{"path": "src/a.py", "content": "..."}],
  "citations": ["E1"],
  "validation": {"ok": true, "errors": []},
  "note": "proposal only; not written, not applied, not executed"
}
```

---

## 3. 校验

```text
path 必须相对、无 ..
扩展名白名单
Python 必须 ast.parse 通过
文件大小 ≤ 200KB
citations 必须是已检索证据
target_paths 限制修改范围
```

失败：

```text
422 + errors
不返回半成品
```

无证据：

```text
422 evidence insufficient
```

LLM 不可用：

```text
503
不伪造 proposal
```

---

## 4. 代码

```text
code_rag/implement.py
  build_prompt
  parse_response
  validate_files
  build_proposal

routes/code_libraries.py
  POST /implement
```

---

## 5. 安全边界

```text
不写文件
不执行代码
不自动 apply
不访问网络
不读生产库以外的数据
```

执行阶段才需要：

```text
独立 sandbox
rootless / no network / CPU+mem+time
```

---

## 6. 测试

```text
tests/test_code_implement.py
  JSON fence
  prompt/evidence
  Python syntax
  path escape
  proposal not applied
```

---

## 7. 下一步

```text
1. 人工审批 + apply 接口
2. patch/diff 预览
3. L7 sandbox
```

在 L7 之前，不能宣称“能执行代码”。

---

## 8. 人工审批 + apply（客户端）

服务端不写源码。

```text
1. /implement 返回 proposal JSON
2. 人工审查 files/citations/validation
3. 保存为 proposal.json
4. 在目标 worktree 执行：

python scripts/apply_proposal.py --proposal proposal.json --root . --approve
```

安全：

```text
必须 --approve
路径必须在 --root 下
先静态校验
不执行
原子写文件
```

新增：

```text
scripts/apply_proposal.py
tests/test_apply_proposal.py
```

citations 现在必须非空（使用证据时）。

## 9. 真实端到端结果（2026-11-17）

```text
/implement:
  files = 1 (src/example_norm.py, 583 chars)
  citations = ["E1"]
  validation.ok = true
  未写盘
```

客户端 apply：

```text
python scripts/apply_proposal.py --proposal proposal.json --root <tmp> --approve
WROTE <tmp>/src/example_norm.py
```

结论：

```text
L6.1 生成 + 引用 + 人工 apply 已闭环
仍不执行代码；L7 未开始
```

## 10. L7 sandbox

```text
scripts/code_sandbox.py
  Docker --network none / read-only / limits / nonroot
  临时 workspace
  unittest 运行
```

实测：

```text
status=passed, exit=0, 7.31s
```

未接公开 API。

## 11. L7.1 worker 接入

```text
scripts/sandbox_worker.py
POST /execute
POST /api/code/libraries/<id>/implement/execute (approve=true)
```

实测：

```text
worker 5.72s passed
app proxy 4.79s passed
```

## 12. 执行审计

```text
code_rag.execution_events
POST/GET /libraries/<id>/executions
```

`/implement/execute` 自动记录。
