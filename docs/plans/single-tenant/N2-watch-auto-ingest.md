# N2 计划表：Watch 自动入库

> 阶段：N2  
> 状态：已完成  
> 依赖：N1  
> 目标：watch 全文候选进入同一个 ImportSession；auto_stage=true；auto_publish=false。

---

## 1. 决策

| 编号 | 决策 | 结论 |
|---|---|---|
| N2-1 | 入口 | watch 全文候选 |
| N2-2 | 管线 | ImportSession |
| N2-3 | auto_stage | true |
| N2-4 | auto_publish | false |
| N2-5 | 状态 | 建库后仍是 draft |
| N2-6 | 开关 | `SCIPAL_WATCH_IMPORT_SESSION=1` |
| N2-7 | fallback | 旧直接 JATS 导入保留 |

---

## 2. 流程

```text
watch run
  -> selected candidate
  -> Europe PMC JATS
  -> save XML
  -> ImportSession
  -> PaperLaneAdapter(build=True)
  -> paper_reviews draft
  -> 不 publish
```

---

## 3. 产物

```text
services/watch/import_session.py
services/watch/runner.py hook
tests/test_watch_import_session.py
```

---

## 4. 验收

```text
1. watch JATS 走 ImportSession
2. paper 建库成功
3. review=draft
4. published 不存在
5. 旧路径仍可用
6. import_id 可追踪
```

---

## 5. 验收结果

```text
ImportSession bridge
paper built
review draft
published NULL
2 tests
```

## 6. 不在 N2

```text
自动发布
watch UI 改动
摘要-only 入库
外部 PDF 批量
```
