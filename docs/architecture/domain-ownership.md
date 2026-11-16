# 领域所有权与公开契约

> 日期：2026-11-16  
> 状态：D0  
> Owner 采用当前单一维护者，后续可拆

---

## 1. 总表

| 领域 | Owner | 公开入口 | 允许依赖 | 禁止依赖 |
|---|---|---|---|---|
| platform | williamchen520 | auth / workspace / library registry / control plane | 无 | 所有业务领域 |
| literature | williamchen520 | papers / search / corpus | platform | code_rag / review / data |
| code_rag | williamchen520 | `/api/code/*` proxy + code service | platform（只读） | literature / review / data |
| review | williamchen520 | reviews / review actions / writing | platform / literature | code_rag / data |
| data | williamchen520 | data sandbox / profile | platform | 其他领域 |
| frontend | williamchen520 | HTTP / browser | HTTP only | Python 领域内部 |

原则：

```text
domain -> platform      允许
domain -> 自己的 service 允许
domain -> 其他 domain   只能走公开契约
禁止直接 import 其他 domain 内部模块
```

---

## 2. platform

负责：

```text
auth / session / workspace / role
library registry
RAG control plane
audit
API 组装
```

路径：

```text
services/platform/
services/tenancy/
services/auth/
routes/auth*.py
routes/libraries.py
routes/tenancy.py
routes/rag_control.py
api_server.py
```

契约：

```text
GET  /api/libraries
POST /api/libraries
GET  /api/workspaces
POST /api/auth/login
ARCHITECTURE.json
```

验收：

```text
tests.test_architecture_contract
tests.test_libraries_routes
tests.test_tenancy*
```

失败模式：

```text
workspace 泄漏
跨租户 library 可见
```

---

## 3. literature

负责：

```text
PDF/JATS/HTML 解析
paper/section/paragraph/sentence
search / evidence
paper reader
```

路径：

```text
services/papers/
services/search/
build_db/
routes/papers_actions*.py
routes/search.py
routes/imports.py
routes/abstracts.py
```

契约：

```text
GET  /api/papers/<id>/outline
GET  /api/papers/<id>/evidence
POST /api/evidence/search
GET  /api/search
```

验收：

```text
tests.test_papers_routes
tests.test_paper_reader
tests.test_paper_evidence
tests.test_build_database_characterization
```

失败模式：

```text
无证据回答
page/bbox 丢失
```

---

## 4. code_rag

负责：

```text
code library / snapshot / unit
BM25 / bm25_map / Zoekt
context / answer / feedback
environment metadata
```

路径：

```text
code_rag/
routes/code_libraries.py
```

契约：

```text
GET  /api/code/libraries
GET  /api/code/libraries/<id>/tree
POST /api/code/libraries/<id>/search
GET  /api/code/libraries/<id>/context
POST /api/code/libraries/<id>/answer
```

验收：

```text
tests.test_codebase_intelligence
tests.test_code_answer
tests.test_environment*
tests.test_code_rag*
```

失败模式：

```text
跨 workspace 可见
无证据回答
版本元数据错配
```

已知例外：

```text
code_rag/authz.py 只读 core.libraries
见 CodeRAG-isolation-audit.md
```

---

## 5. review

负责：

```text
outline / draft / citation verification
systematic review
writing
```

路径：

```text
services/review/
services/writing/
routes/reviews.py
routes/review_actions.py
routes/review_projects*.py
```

契约：

```text
POST /api/review/generate
POST /api/review/outline
GET  /api/reviews/<id>
POST /api/review/search_and_assign
```

验收：

```text
tests.test_review_generator_characterization
tests.test_write_draft_loop
tests.test_review_actions_routes
tests.test_systematic_review
```

失败模式：

```text
无引用句子
引用 ID 不匹配
大纲/证据错配
```

---

## 6. data

负责：

```text
本地 xlsx/csv/tsv/docx
聚合 / 脱敏 / cloud gate
```

路径：

```text
services/data_sandbox/
routes/data.py
```

契约：

```text
POST /api/data/profile
POST /api/data/aggregate
POST /api/data/cloud-gate
```

验收：

```text
tests.test_data_sandbox*
tests.test_data_profile*
```

失败模式：

```text
原始行上传云端
小样本泄漏
```

---

## 7. frontend

负责：

```text
HTML / CSS / JS
PDF.js
页面流程
```

路径：

```text
frontend/
```

契约：

```text
只通过 HTTP API
不假设内部模块结构
```

验收：

```text
手动 smoke
route contract
```

失败模式：

```text
前端绕过 workspace
直接拼 SQL/内部 ID
```

---

## 8. 领域变更规则

```text
改契约 -> 先改本文档 + 测试
跨领域 -> 只能调公开入口
新增依赖 -> 更新允许/禁止表
删除领域 -> 先迁移契约
```

---

## 9. 当前差距

```text
owner 仍是单人
领域间依赖靠 import 边界粗检
没有 staging
没有 merge queue
没有契约级影响分析
```

对应 D1–D4。
