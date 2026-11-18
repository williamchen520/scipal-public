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

## 4. 当前未做

```text
没有 HTTP 路由
没有接账本 revision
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
