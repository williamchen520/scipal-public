# N1 计划表：审查与发布门禁

> 阶段：N1  
> 状态：已完成  
> 依赖：N0  
> 目标：导入默认 draft；质量检查 + 人工批准；draft -> reviewed -> published；不直接发布。

---

## 1. 决策

| 编号 | 决策 | 结论 |
|---|---|---|
| N1-1 | 状态表 | `paper_reviews`，不改 `papers` |
| N1-2 | 初始状态 | `draft` |
| N1-3 | 质量检查 | title/abstract/sections/paragraphs/sentences |
| N1-4 | 人工批准 | `approve` / `reject` |
| N1-5 | 发布 | 只允许 `reviewed -> published` |
| N1-6 | 自动发布 | 禁止 |
| N1-7 | code 绑定 | 有 validated link 记 info；不阻塞 |

---

## 2. 状态机

```text
draft
  -> reviewed（approve）
  -> rejected（reject）
reviewed
  -> published
rejected
  -> reviewed（重新 approve）
```

---

## 3. API

```text
GET  /api/papers/<id>/review
POST /api/papers/<id>/review      {decision: approve|reject, notes}
POST /api/papers/<id>/publish
```

---

## 4. 产物

```text
deploy/sql/049_paper_reviews.sql
services/papers/review.py
routes/papers_actions.py
tests/test_paper_review.py
```

---

## 5. 验收

```text
1. import 后自动 draft
2. 质量检查返回指标
3. approve -> reviewed
4. reject -> rejected
5. draft 直接 publish 拒绝
6. reviewed -> published
7. 不自动 published
```

---

## 6. 验收结果

```text
draft -> publish blocked
approve -> reviewed
publish -> published
18 sections / 1390 abstract
3 tests passed
```

## 7. 不在 N1

```text
多人会签
版本化 review 历史
前端审阅页
自动发布
```
