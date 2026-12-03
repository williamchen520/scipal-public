# 实验记录：N2 Watch 自动入库

> 日期：2026-11-14  
> 范围：N2  
> 状态：通过  
> 结论：watch 全文候选可走 ImportSession；只 stage，不 publish

---

## 1. 流程

```text
watch full-text candidate
  -> Europe PMC JATS
  -> documents_xml/<PMCID>.xml
  -> ImportSession
  -> PaperLaneAdapter(build=True)
  -> paper_reviews draft
  -> 不 publish
```

## 2. 开关

```text
SCIPAL_WATCH_IMPORT_SESSION=1
```

未启用时保留旧 direct JATS import。

## 3. 真实 bridge

```text
import_id  imp_2477d1d0d965474b
paper_id   paper_import_6fb7a09b1bab
status     built
review     draft
published  NULL
```

## 4. 测试

```text
test_watch_import_session 2 passed
```

## 5. 已验证

```text
ImportSession 创建
JATS -> paper build
review 自动 draft
不自动 publish
旧路径保留
```

## 6. 尚未

```text
真实 watch run 网络联调
watch item 记录 import_id
摘要-only 入库
```

## 7. 结论

```text
N2 成立：
  watch -> ImportSession
  auto_stage=true
  auto_publish=false
```
