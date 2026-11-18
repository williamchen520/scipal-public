# 手稿润色 skill：端到端样例

> 日期：2026-11-18  
> 状态：checker + 样例，未接自动改稿  
> skill：`skills/manuscript-polish/SKILL.md`

---

## 1. 输入

```text
examples/manuscript-polish/original.txt
```

```text
In this exploratory analysis, treatment was associated with response in 12 of 40 patients [1].
The finding may be consistent with prior work [2].
```

---

## 2. 安全润色

```text
polished_safe.txt
```

改了句子结构，但保留：

```text
[1] [2]
12 / 40
associated
may
consistent with
```

checker：

```text
exit 0
```

---

## 3. 违规润色

### 3.1 改引用

```text
[1] -> [3]
```

checker：

```text
exit 1
citations changed or reordered
numbers/units changed
```

### 3.2 加强因果

```text
associated -> causes
may 被删除
```

checker：

```text
exit 1
causal language strengthened
hedges removed
```

---

## 4. 边界

```text
checker 只守语言硬约束
它不是 evidence audit
不写 evidence ledger
不判断 claim 是否科学成立
```

事实核查仍走：

```text
evidence ledger
claim -> evidence
error lifecycle
```

---

## 5. 一句话

```text
润色可以改句子
不能改引用、数字、hedge、因果强度
```
