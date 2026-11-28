# 实验记录：A 标注层

> 日期：2026-11-14  
> 范围：A0–A3  
> 状态：通过  
> 结论：标注层独立可 CRUD；不写 canonical

---

## 1. 数据

```text
paper_annotations
  annotation_id
  paper_id
  para_id / sentence_id
  kind / color / comment / tags
  created_by / created_at / updated_at
  deleted_at
```

约束：

```text
highlight/question 必须有目标
note 可 paper-level
kind/color 白名单
软删除
```

## 2. API

```text
GET    /api/papers/<id>/annotations?scope=paper
POST   /api/papers/<id>/annotations
PATCH  /api/papers/<id>/annotations/<ann_id>
DELETE /api/papers/<id>/annotations/<ann_id>
```

说明：

```text
GET 不带 scope 仍是 PDF 注释
scope=paper 才读 paper_annotations
```

## 3. 验证

```text
sentence annotation     ok
paragraph annotation    ok
paper-level note        ok
cross-paper target      rejected
invalid kind/color      rejected
tag filter              ok
soft delete             ok
paper-scoped update     ok
canonical counts        unchanged
```

## 4. 测试

```text
test_paper_annotations 8 passed
```

其中 5 个是临时 paper/para/sentence 的数据库集成测试。

## 5. 结论

```text
A 完成：
  人读论文的标注可以留下来
  标注与 canonical 解耦
  后续可作为 evidence/claim 的输入
```
