# Codebase Module Map

> 日期：2026-12-16（补充 web / MCP / plugins / DSH bundle）  
> 目的：先写边界，不写实现细节  
> 执行检查：`python scripts/check_import_boundaries.py --strict`

---

## 1. 分层

| 模块 | 职责 | 允许依赖 | 禁止依赖 | owner |
|---|---|---|---|---|
| `routes/` | HTTP 入口、参数、鉴权、proxy | `services/`, `code_rag/` | `api_server` | unassigned |
| `services/` | 领域逻辑、检索、综述、入库服务 | `build_db/`, `code_rag/` | `routes/`, `api_server` | unassigned |
| `code_rag/` | 独立代码检索/上下文/回答 | 标准库、自身配置 | `routes/`, `services/`, `build_db/`, `api_server` | unassigned |
| `build_db/` | 语料/代码入库管线 | `services/` | `routes/`, `api_server` | unassigned |
| `web/` | Human UI（Vue 3 + TypeScript + Vite） | SciPal HTTP API | DB、services | unassigned |
| `mcp_server/` | DSH-facing MCP adapters | SciPal HTTP API、局部 helper | 直接 DB、core 内部实现 | unassigned |
| `plugins/` | Flask 运行时插件 / adapter | 插件 SDK、配置 | core 内部实现（按 `check_plugins.py`） | unassigned |
| `packages/dsh-scipal/` | DSH bundle / bridge / boundary policy | 无 | SciPal core、DB | unassigned |
| `scripts/` | 运维/评测/生成器 | 任意 | — | unassigned |
| `tests/` | 测试 | 任意 | — | unassigned |

---

## 2. 关键边界

```text
routes 不反向 import api_server
services 不 import routes
code_rag 不依赖应用层
build_db 不 import routes/api_server
```

`code_rag` 的 workspace 校验是唯一 core 读例外：

```text
code_rag/authz.py -> scipal_core.libraries (SELECT only)
```

---

## 3. 大文件（先测量，不先拆）

```text
review_generator.py   121 KB
papers_actions.py      62 KB
build_database.py      55 KB
```

拆分前提：

```text
边界检查通过
有测试
行为不变
```

---

## 4. 路由清单

```text
docs/architecture/generated/routes.json
docs/architecture/generated/routes.md
```

生成/校验：

```bash
python scripts/export_routes.py --write
python scripts/export_routes.py --check
```

## 5. 全局代码地图

- 生成物：[generated/code-map.md](generated/code-map.md)
- 数据：[generated/code-map.json](generated/code-map.json)
- 来源：`ARCHITECTURE.json`；不要手改生成物
- 校验：`python scripts/export_code_map.py --check`
