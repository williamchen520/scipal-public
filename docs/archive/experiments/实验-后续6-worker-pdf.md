# 实验记录：后续优先级 6（worker 常驻 + PDF fast path）

> 日期：2026-11-14  
> 状态：代码通过；服务安装未执行  
> 结论：worker 可守护运行；文本 PDF 默认走 PyMuPDF fast path

---

## 1. worker lease

新增：

```text
SCIPAL_IMPORT_LEASE_SECONDS  默认 7200
```

`claim_next()` 会先把超时的 `running` 回收为 `queued`，再 claim。  
避免 worker 崩溃后会话永久卡在 running。

## 2. 常驻脚本

```text
scripts/import_worker_daemon.ps1
scripts/install_import_worker.ps1
```

运行：

```powershell
powershell -File scripts\import_worker_daemon.ps1
```

安装登录自启：

```powershell
powershell -File scripts\install_import_worker.ps1
```

日志：

```text
logs\import_worker.log
```

注意：

```text
本次只写脚本，未在机器上注册计划任务
```

## 3. PDF fast path

新增：

```text
services/papers/pdf_fast.py
```

规则：

```text
PyMuPDF 文本 >= 1000 字符
  -> sections = 每页 blocks
  -> paper_build
  -> parse_engine=pymupdf-fast
  -> build sentences

文本不足 / 提取失败
  -> Docling parse_and_store
```

开关：

```text
SCIPAL_PDF_FAST=1  默认
SCIPAL_PDF_FAST=0  关闭
```

## 4. 真实 smoke

```text
PDF PMC13612245.pdf
paper paper_import_f9caacd7f613
title Chernobyl at 40 years...
paragraphs 34
sentences 308
parse_engine pymupdf-fast
```

## 5. 测试

```text
test_pdf_fast          2 passed
test_import_queue      3 passed
test_import_fallback   3 passed
test_import_lanes      7 passed
test_paper_review      3 passed
合计                  15 passed
```

## 6. 边界

```text
扫描件/无文本 PDF -> Docling
PyMuPDF fast path 不保留 page/bbox 到 canonical
daemon 是 supervisor，不是 Windows 服务
安装脚本需要用户权限
```

## 7. 结论

```text
worker 常驻脚本可用
lease 回收可用
PDF fast path 可用
Docling fallback 保留
```
