# 证据约束重写（v0）

> 日期：2026-11-18  
> 状态：纯服务，未接路由/UI  
> 代码：`services/qa/evidence_rewrite.py`

---

## 1. 输入

```text
question
paragraph
evidence[]（只允许这些）
instruction
llm
```

---

## 2. 规则

```text
只准引用 [P1]..[Pn]
不得引入外部事实
证据不足要明说
```

---

## 3. 输出

```text
status: draft | rejected
reason: no_evidence | out_of_scope_evidence
draft
used_sentence_ids
unknown_labels
evidence_count
```

`rejected`：

```text
引用了不存在的 [P#]
或输出为空
```

---

## 4. HTTP

```text
POST /api/audit/ledgers/<answer_id>/rewrite
{"claim_id":"cl_1","evidence_ids":["s1","s2"],"instruction":"..."}
```

返回 draft：

```text
status / draft / used_sentence_ids / unknown_labels
```

不改账本。

仍未做：

```text
没有接 revision
没有 diff
没有 verification
没有人工接受按钮
```

---

## 5. 接入计划

```text
POST /api/audit/ledgers/<id>/rewrite
  -> draft 返回
  -> 人工接受
  -> 生成新账本版本
  -> verification
  -> error closed
```

---

## 6. 一句话

```text
重写不是自由生成
只能在使用者选中的证据范围内重组文字
```

## 7. UI

```text
勾选 evidence
claim 上点 rewrite
显示 draft
接受 -> rewrite_claim revision
丢弃 -> 不落库
```

接受后：

```text
新 answer_id
parent_answer_id
error status=repaired
```

## 8. Revision gate

接受 draft 时：

```text
rewrite_claim 必须带 evidence_ids
draft 中 [P#] 不得超过 evidence_ids 数量
```

越界：

```text
400 rewrite cites out-of-scope evidence
```

实测：

```text
LLM draft 引用 [P3]
evidence 只给 2 条
rewrite 返回 rejected
API revision 也必须拒绝
```

## 9. 合法路径实测（2026-11-18）

```text
ledger       ans_a128ff083ff1
evidence     10
selected     6
rewrite      draft
revision     ans_d24b7e5d2dc6
error        repaired
```

说明：

```text
4 条证据时 LLM 越界 -> rejected
6 条证据时 draft 合法 -> 接受成功
```

结论：

```text
证据范围越窄，越容易触发 out_of_scope
这是约束生效，不是系统失败
```

## 10. 完整闭环实测（2026-11-18）

```text
start      ans_78e201a4ccb8
claims 1 / evidence 10
select 6
rewrite    draft
revision   ans_ec07239cb10c
error      repaired
verified
closed     200 verification=True
diff       claims changed=['cl_1']; evidence 10->10
```

结论：

```text
发现 -> 选证 -> AI 重写 -> 人工接受 -> 服务端验证 -> 关闭
```

关闭不是客户端声明，是服务端重新验证后的结果。
