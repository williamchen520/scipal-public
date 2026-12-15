# E7 计划表：ImportSession 接租户

> 阶段：E7  
> 状态：已完成  
> 依赖：E6  
> 解冻：2026-12-15 T-001 Phase 2

---

## 1. 目标

```text
ImportSession 按 tenant 隔离 staging/source 根目录
XML / HTML / PDF -> paper lane
 Python / R / Rmd / repo / zip -> code lane
未知格式 -> quarantine
```

---

## 2. 决策

| 编号 | 决策 | 结论 |
|---|---|---|
| D7-1 | 暂存 | `data/tenants/<tenant>/imports/staging` |
| D7-2 | 来源 | `data/tenants/<tenant>/imports/source` |
| D7-3 | 环境覆盖 | `SCIPAL_IMPORT_*_ROOT` 下再按 tenant 分区 |
| D7-4 | 租户校验 | 非法 tenant 在进入 session 前拒绝 |
| D7-5 | 分流 | 沿用既有 paper/code/quarantine router |

---

## 3. 任务表

| 子任务 | 内容 | 产物 | 验收 |
|---|---|---|---|
| E7.1 | tenant staging/source | `services/imports/upload.py` | 按 tenant 分区 |
| E7.2 | tenant 校验 | `services/imports/session.py` | 非法 tenant 拒绝 |
| E7.3 | lane 路由 | 既有 `services/imports/router.py` | XML/HTML/PDF/code |
| E7.4 | 单测 | `tests/test_import_tenant_routing.py` | 通过 |
| E7.5 | 文档 | 本文件 + JSON | 一致 |

---

## 4. 不在 E7 范围

```text
E8 quota / delete / migration
C-001 CodeRAG
外部 GitHub / Zenodo 专用 adapter
真实租户独立 DB 的 lane DSN 切换（另立阶段）
```

---

## 5. 验收

```text
1. acme/beta staging root 不同
2. acme/beta source root 不同
3. 非法 tenant 拒绝
4. XML/HTML/PDF 走 paper lane
5. python/repo 走 code lane
6. unknown 走 quarantine
7. 单测通过
```
