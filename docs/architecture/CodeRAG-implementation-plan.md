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
