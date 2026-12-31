# Sci-Pal 项目说明书（给 AI 代码助手）

> **最高优先级：先读 [`.dsh_rules`](.dsh_rules)，再读本文件。**
> 未加载规则前，不得修改代码、写数据库、创建或合并 PR。
> 违反规则必须立即报 `RULE_VIOLATION`。

> 本文件帮助 AI 代码助手快速理解项目架构、代码规范和开发约定。
> 每次修改代码前请先阅读本文件。

> **架构宪法（最高安全红线）**：[`ARCHITECTURE.json`](ARCHITECTURE.json) **只读**。
> AI 不得直接修改；必须先输出拟修改 JSON + 原因，等待人类回复 **“批准修改”**。
> 测试失败若与契约不一致，只能改 Python 适配 JSON，禁止反向改 JSON 参数。
> 批准后的 commit message 必须含 `[APPROVED_BY_HUMAN]`。
> 详见 [docs/开发流程规范.md](docs/开发流程规范.md)。

> **全自动施工闭环**：默认自主写代码 → validate → 全量测试 → 写 Worklog → 建 PR。
> 只有循环报错、核心鉴权、不可逆数据操作、研究裁决、JSON 未获批准、>300 行重构才停下来问。
> PR 状态 `Pending Review`；只有人类回复 **“批准合并”** 才能合并。

> **离线降级红线**：云端 API 断服、降级到本地 Ollama 时，禁止写代码、改 JSON、重构路由。
> 本地模型只允许摘要、意图识别、闲聊问答；用户要求写代码时直接拒答：
> **“当前处于离线降级模式，无法进行代码重构，请等待云端恢复。”**

> **测试分级**：当前是单机开发态。PR 门槛 = validate_arch + 受影响模块测试 + 全量 unittest + smoke。
> 50/100 并发、异地备份、告警、30 天观察属于上服务器前的生产态门槛，不阻塞当前开发。

## 项目概述

**Sci-Pal** 是一个本地化部署的科研文献 RAG（检索增强生成）系统，用于：
- 搜索本地学术文献库（向量+BM25+实体+重排多路召回）
- 按大纲章节自动检索、分配论文、撰写综述
- RAG 学术问答
- 在线搜索 NCBI PubMed/PMC 并下载入库
- 实时搜索 Protocols.io 实验方法（不下载，API 对接）

**技术栈**：Python 3.12 + Flask + PostgreSQL 16 / pgvector + Vue 3 + TypeScript + Vite + scispacy；LLM 可按部署配置使用本地 Ollama 或云端 API

## 项目结构

模块树以生成文件为准，不在本文件手写：

- `codemap.md`：模块、文件、生产行数
- `docs/architecture/generated/`：绑定图、导入图、路由流
- `docs/architecture/generated/routes.json`：路由清单

生成命令：

```bash
python scripts/export_codemap.py --write
python scripts/export_routes.py --write
python scripts/export_code_graph.py --write
```

## 核心架构原则（必须遵守）

### 1. 检索层与数据层解耦
- **PostgreSQL 16 + pgvector** 是当前运行时主存储：承载内部关系、论文元数据/章节/证据、段落向量与全文检索（GIN tsvector，可选 ParadeDB）
- SQLite / ChromaDB 属于归档或历史兼容路径（见 `ARCHITECTURE.json` 的 `archived SQLite/Chroma`），不要把它们当作新功能的默认存储
- 数据通过 paper_id 等稳定标识挂钩；**新增数据只更新数据库和索引，不应要求修改检索接口**

### 2. 三层数据架构
| 层级 | 方式 | 数据源 |
|------|------|--------|
| 第一层 | 直接对接（API实时调用，不下载） | Protocols.io |
| 第二层 | API实时检索（调搜索API，不建向量库） | NCBI PubMed/PMC在线搜索、Dockstore、bio.tools |
| 第三层 | 本地建库（下载→解析→建向量索引） | PMC全文XML、PubMed摘要、Bio-protocol |

### 3. 综述生成流程（V32.1+）
1. 选择预设大纲模板（不是自动生成大纲）
2. 编辑大纲关键词
3. **按大纲章节关键词搜索并分配论文**（search_and_assign_papers）
4. 分章节生成，渐进式上下文注入
5. 证据-声明矩阵验证
6. 迭代精炼 + 5维评分

### 4. 综述生成不需要关系抽取和冲突检测
- 这些是问答功能用的
- 综述生成时直接跳过（V31.82）

## 模型配置（V33.9）

| 模型 | 用途 | 显存 |
|------|------|------|
| qwen2.5:3b | 轻量任务（生成大纲、证据抽取） | ~2GB |
| qwen2.5:7b-instruct-q4_K_M | 重量任务（写综述、问答） | ~4.5GB |
| BAAI/bge-base-en-v1.5 | Embedding | ~1.5GB |
| BAAI/bge-reranker-base | Reranker | ~1.2GB |
| **总计** | | **~7.2GB / 8GB** |

- 本地路径：`D:\models\models\BAAI--bge-base-en-v1.5` 和 `BAAI--bge-reranker-base`
- Reranker 的 config.json 必须手动加 `"model_type": "bert"`
- Ollama API：`http://localhost:11434`

## 环境变量

```bash
# .env 文件或 PowerShell 环境变量
SCIPAL_PROTOCOLS_IO_TOKEN=your_protocols_io_token
NCBI_API_KEY=your_ncbi_api_key
NCBI_EMAIL=your_email@example.com
OLLAMA_BASE_URL=http://localhost:11434
```

## 数据库路径（历史/归档参考）

```
当前运行时：PostgreSQL（deploy/sql/，以 SCIPAL_* DSN 连接；核心库 schema 见 deploy/sql/scipal_core_schema.sql）
以下为历史 SQLite/Chroma 路径，仅作归档参考：
data/research.db              # 历史 SQLite 主库
data/chroma/                  # 历史全文向量库
data/protocols_io_cache/      # Protocols.io API 缓存
```

## 代码规范

### Python
- Python 3.12，类型注解（typing）
- **英文注释**（用户偏好）
- 类名用 PascalCase，函数/变量用 snake_case
- 每个模块开头有 docstring 说明功能
- 错误处理用 try/except，打印中文日志（print 带 emoji）

### 前端
- 前端架构必须登记在 `ARCHITECTURE.json` 的 `architecture.frontend`，并由 `scripts/check_frontend_boundary.py` 校验。
- 新前端统一放在 `web/`：Vue 3 + TypeScript + Vite；未经 RFC 不引入第二个框架。
- 旧页面 `frontend/*.html` + `frontend/src/*.js` 只做维护；新增产品功能应进 `web/`。`frontend/package-workbench.html` 是 C7 的受治理例外，迁移前修改需同步 `ARCHITECTURE.json` 和本文。
- 页面不得直接 `fetch('/api/...')`；所有请求走 `web/src/api/client.ts`（typed client）。
- 生产环境 SPA 与 API **子域隔离**：`app.<domain>` / `api.<domain>`；具体见 `docs/architecture/vue3-adapter-rfc.md`。
- `scripts/scipal_desktop.py` 是 PyWebView POC，只通过 SciPal API 通信，不直接连接 PostgreSQL，不持有模型密钥。
- 不在前端保存长期 token；会话用 HttpOnly cookie，写操作带 CSRF 头。
- 许可、撤稿、删除权限必须在 UI 有可见状态，不能只靠后端拦。
- 新页面必须带 Playwright E2E；组件逻辑用 Vitest。
- 前端架构变更必须同步：`ARCHITECTURE.json`、本文件、`docs/architecture/vue3-adapter-rfc.md`、`docs/architecture/generated/`。

### 版本号
- 格式：V33.x（主版本.次版本）
- 每次功能更新递增次版本号

## 开发约定（重要！）

### 每次修改代码后必须同步更新：
1. **docs/Research_Logs_Index.md** — 新增调研/实验档案时加一行
2. **tests/** — 增加或更新对应测试；按变更范围运行定向测试，合并前按 `docs/协作规范.md` 跑全量与门禁
3. **相关门禁/生成物** — 若改动架构、路由、契约或前端边界，运行 `scripts/validate_arch.py`、`scripts/precheck_*.py`、`scripts/generate_all.py --check` 等对应检查；`self_check.py` 已移除，不再新增该文件检查项

### 不能做的事：
- 不要在应用进程内引入第二套自治多智能体编排；外部 DSH/MCP Agent 只能作为受控客户端，通过现有鉴权、human gate 和审批链访问核心 API
- 不要修改检索层接口来适配新数据（数据层自己适配）
- 不要删除已保存的 7 章节大纲模板
- 不要在综述生成流程里加关系抽取/冲突检测
- 不要把 Protocols.io 数据下载到本地建库（直接 API 调用）

### Git 提交规范：
- commit message 使用 Conventional Commits：`fix:` / `feat:` / `test:` / `docs:` / `chore:`，后接简要描述（不再强制 `V33.x:` 前缀）
- 修改 `ARCHITECTURE.json` 的提交必须经人类批准并包含 `[APPROVED_BY_HUMAN]`
- 推送到 Gitee 私有开发镜像：`https://gitee.com/williamsucas/sci-pal`；
  公开快照：`https://gitee.com/williamsucas/sci-pal-public`（只读，不作为开发分支）；
  合并到 `dev`/`main` 仍需人类明确批准

## 启动方式

```powershell
# PowerShell
cd D:\sciPal
.\venv_sciPal_py312\Scripts\Activate.ps1
python api_server.py
# 访问 http://127.0.0.1:5000
```

## 能力边界（2026-12 审计复核）

- “独立仲裁”目前是冲突检测 + 人工工单/审批流程，不是自动裁决器；AI 只整理证据，最终裁决由人类完成。
- 架构中不少能力是协议/模块实现（服务、契约、schema、runner），不一定已端到端接入生产运行时；对外表述以实际路由与接线为准。
- 默认套件与环境套件分开统计：环境测试在默认运行中显示为 skipped，发布前需显式运行 PostgreSQL/运行环境套件。

## 已知问题和注意事项

1. **Windows 控制台编码**：所有打印必须用 emoji/中文，Python 脚本开头强制 `sys.stdout.reconfigure(encoding='utf-8')`
2. **GitHub API 限流**：nf-core 下载遇 403 时自动等待 60 秒重试
3. **PubMed 筛选语法**：`free full text[Filter]`，不要用 `"open access"[Filter]`（不存在）
4. **Reranker 模型**：config.json 缺 `model_type: bert` 会报 "Unrecognized model"
5. **显存**：RTX 4060 8GB，重量模型必须用 Q4 量化版，否则爆显存
6. **SQLite FTS**：查询语法注意关键词不要当列名（之前出过 "no such column: Immunity" 的错）
