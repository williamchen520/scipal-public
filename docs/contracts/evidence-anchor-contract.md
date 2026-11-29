# Evidence Anchor Contract

> 版本：0.1（design only）
> 日期：2026-11-29
> 状态：设计稿；**不执行 migration**
> 实现：`services/evidence/ref.py`
> 约束：旧 literature/code 锚点必须继续可用

## 1. 当前模型

```text
source_kind: literature | code
literature anchor: char_start, char_end
code anchor: file_path, line_start, line_end
```

当前 `EvidenceRef` 还携带：

```text
document_id
node_id
quote
section_path
source_marker
relation
strength
tree_hash
```

## 2. 扩展目标

Bio 证据需要三种新形态：

```text
file:
  path
  sha256
  size_bytes?
  media_type?

record:
  table
  row
  field
  row_key?
  schema?

metric:
  name
  value
  unit
  threshold
  comparator  # lt/lte/gt/gte/eq
```

## 3. 统一锚点

建议在 `anchor` 内增加：

```json
{
  "anchor_type": "file|record|metric",
  "path": "...",
  "sha256": "...",
  "table": "...",
  "row": "...",
  "field": "...",
  "name": "...",
  "value": 0.92,
  "unit": "...",
  "threshold": 0.9,
  "comparator": "gte"
}
```

兼容规则：

```text
没有 anchor_type -> 按 source_kind 推断旧锚点
literature -> char_start/char_end
code -> file_path/line_start/line_end
新类型必须有 anchor_type
```

## 4. 兼容策略

```text
读：旧 anchor 不要求 anchor_type
写：新 anchor 必须显式 anchor_type
序列化：保留未知字段，禁止丢字段
hash：旧 tree_hash 不变；新锚点单独 version
```

## 5. Migration 前置条件

本文件**不定义 migration**。真正落地前必须：

```text
1. 单独 schema 契约
2. 旧数据回填/双读策略
3. 旧锚点回归
4. 新锚点各一条断言
5. 人类批准
```

## 6. 断言

```text
file anchor: path + sha256 都存在
record anchor: table + row + field 都存在
metric anchor: value + threshold + comparator 合法
旧 literature/code anchor: 不回归
```

## 7. 禁止

```text
无锚点 quote
只存日志文本
用自由文本替代 metric
丢未知 anchor 字段
```
