# A 计划表：标注层

> 阶段：A  
> 状态：已完成  
> 依赖：N3  
> 目标：高亮/批注/问题作为独立对象挂到 paragraph 或 sentence，不改 canonical。

---

## 1. 决策

| 编号 | 决策 | 结论 |
|---|---|---|
| A-1 | 表 | `paper_annotations` |
| A-2 | 目标 | `para_id` 或 `sentence_id` |
| A-3 | 类型 | `highlight` / `note` / `question` |
| A-4 | 颜色 | yellow / green / blue / red / purple |
| A-5 | 标签 | JSONB 数组 |
| A-6 | 删除 | 软删除 `deleted_at` |
| A-7 | 权限 | 登录用户；记录 `created_by` |
| A-8 | canonical | 只读，不写 paragraphs/sentences |

---

## 2. 表

```sql
CREATE TABLE paper_annotations (
    annotation_id text PRIMARY KEY,
    paper_id text NOT NULL,
    para_id text,
    sentence_id text,
    kind text NOT NULL DEFAULT 'highlight'
        CHECK (kind IN ('highlight','note','question')),
    color text NOT NULL DEFAULT 'yellow'
        CHECK (color IN ('yellow','green','blue','red','purple')),
    comment text NOT NULL DEFAULT '',
    tags jsonb NOT NULL DEFAULT '[]'::jsonb,
    created_by text NOT NULL DEFAULT '',
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    deleted_at timestamptz,
    CHECK (para_id IS NOT NULL OR sentence_id IS NOT NULL OR kind = 'note')
);

CREATE INDEX idx_annotations_paper ON paper_annotations(paper_id)
    WHERE deleted_at IS NULL;
CREATE INDEX idx_annotations_sentence ON paper_annotations(sentence_id)
    WHERE deleted_at IS NULL;
```

---

## 3. 目标校验

```text
有 para_id:
  SELECT 1 FROM paragraphs WHERE para_id=? AND paper_id=?

有 sentence_id:
  SELECT 1 FROM sentences WHERE sentence_id=? AND paper_id=?

两者都有:
  同一 paper，且 sentence 属于该 para
```

不合法：

```text
404  target not found
409  target does not belong to paper
```

---

## 4. API

```text
GET    /api/papers/<paper_id>/annotations?scope=paper
POST   /api/papers/<paper_id>/annotations
PATCH  /api/papers/<paper_id>/annotations/<annotation_id>
DELETE /api/papers/<paper_id>/annotations/<annotation_id>
```

POST：

```json
{
  "sentence_id": "paper_x_s0001",
  "kind": "highlight",
  "color": "yellow",
  "comment": "关键机制",
  "tags": ["mechanism"]
}
```

返回：

```json
{
  "annotation_id": "ann_...",
  "paper_id": "...",
  "sentence_id": "...",
  "kind": "highlight",
  "color": "yellow",
  "comment": "...",
  "tags": ["mechanism"],
  "created_by": "user_...",
  "created_at": "..."
}
```

---

## 5. 子任务

| 子任务 | 内容 | 产物 | 验收 |
|---|---|---|---|
| A0 | migration | `deploy/sql/050_paper_annotations.sql` | 表/索引/check |
| A1 | service | `services/papers/annotations.py` | 目标校验/软删 |
| A2 | routes | `routes/papers_actions.py` | 4 个 API |
| A3 | tests | `tests/test_paper_annotations.py` | 合法/非法/软删 |

---

## 6. 测试

```text
1. 创建 sentence 标注
2. 创建 paragraph 标注
3. paper-level note
4. 目标不属于 paper 拒绝
5. 非法 kind/color 拒绝
6. 列表排除 deleted
7. 删除后 GET 404
8. canonical 行数不变
```

---

## 7. A0 验收结果

```text
table paper_annotations
indexes 2
check rejects highlight without target
valid note insert/rollback ok
grants writer/reader ok
```

## 8. A1 验收结果

```text
create/list/update/soft delete
 tag filter works
invalid paragraph rejected
```

## 9. A2 验收结果

```text
POST 201
GET scope=paper total=1
PATCH 200
DELETE 200
legacy PDF annotations route intact
```

## 10. A3 验收结果

```text
8 tests passed
3 unit + 5 DB integration
canonical counts unchanged
```

## 11. 不在 A

```text
前端高亮 UI
PDF 选区坐标
标注导出
标注引用到 claim
多人共享
```
