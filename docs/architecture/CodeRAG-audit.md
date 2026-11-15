# CodeRAG 实现盘点

> 日期：2026-11-15  
> 范围：`code_rag/`、`mcp_server/code_server.py`、`routes/code_libraries.py`、`scipal_code`  
> 结论：C0 已集成 code-api/token/active snapshot/最小 UI；workspace 级隔离与 C1-C3 仍未完成

---

## 1. 当前实现

```text
repo
  -> ingest (tree-sitter / regex)
  -> code_sources / code_snapshots / code_files / code_units / code_edges
  -> index (bge-small-zh, 512d)
  -> search (vector 40 + trigram 40 + exact + symbol boost + path weight)
  -> context / trace
```

入口：

```text
CLI        code_rag.ingest / index / resolve / search / context / trace
HTTP API   code_rag.api (port 5010, 默认 127.0.0.1)
主应用代理 routes/code_libraries.py
MCP        mcp_server/code_server.py
```

## 2. 当前数据

```text
sources         6
snapshots       6
files         477
units        2599
edges       11779
embeddings   2118
```

语言：

```text
python      210 files
nextflow    254 files
r            13 files
```

库：

```text
lib_2c5709b07c77  scanpy       1819 units
lib_12473817b941  nf-core/rnaseq 759 units
lib_paper_hcc_r      9
lib_paper_hcc_genomic 8
lib_default           4
```

## 3. 已实现且可用

```text
Python AST / Nextflow block / R / Rmd 解析
file/function/class/process/workflow 单元
imports/calls/cross_language 边
hybrid code search
C3 context（unit + imports + neighbors）
bounded trace（max_hops<=3）
library_id 作用域的 SQL 查询
MCP 只读工具
```

E3 小样本：

```text
10 queries
Hit@1 0.80
Hit@5 1.00
```

但这只是 10 条 smoke，不是 held-out。

---

## 4. P0：发布前必须解决

### P0-1 没有集成进生产（C0 已修复）

C0 已完成：

```text
compose code-api
SCIPAL_CODE_API_URL
内部 token
frontend/code.html
active snapshot
```

原证据：

```text
docker-compose 没有 code_rag.api 服务
deploy env 没有 SCIPAL_CODE_API_URL / SCIPAL_CODE_READ_DSN
routes/code_libraries.py 默认 http://127.0.0.1:5010
frontend 没有代码搜索页面
```

影响：

```text
主应用 /api/code/libraries/<id>/search -> 502
Web 用户无法使用 codeRAG
只有 CLI/MCP 能跑
```

必须：

```text
compose 增加 code-api service
配置 CODE_API_URL / CODE_READ_DSN
启动健康检查
加一个最小 UI
```

### P0-2 租户隔离不在 codeRAG 层（C1 已加校验）

`code_rag/api.py` 没有认证；`mcp_server/code_server.py` 只靠 `library_id`。

```text
任意能访问 code API/MCP 的进程
只要知道 library_id
就能查别的 workspace 的代码
```

C1 已加 `X-SCIPAL-Workspace-Id` + core.libraries 校验；MCP 通过 `SCIPAL_CODE_WORKSPACE_ID` 可选校验。

必须：

```text
code API 内部 token
library_id -> workspace 映射校验
MCP 只暴露当前 workspace 允许的 library
或让 code API 只接受带签名的 internal 请求
```

### P0-3 快照语义不完整（C0 已修复）

`search(snapshot_id="")` 查询同一 library 的**所有 snapshot**：

```text
旧 commit 的 unit 会和新 commit 一起参与排序
同一符号可能重复出现
```

C0 已加 `is_active`、唯一 active 约束；search 默认 active。

必须：

```text
每个 library 一个 active snapshot
search 默认 latest
响应明确 snapshot/commit
旧 snapshot 可归档/删除
```

### P0-4 数据污染与不完整索引（C1 已清理）

```text
lib_default 来自临时路径：
  C:\Users\...\Temp\...\a.py
  G:\runs\n0_e2e.py
4 个 R unit 已补 embedding；coverage health 100%。
```

影响：

```text
测试/临时库进入生产 code DB
health 仍显示 ok
search 可能命中测试代码
```

必须：

```text
清理 lib_default
ingest/index 完成时校验 coverage
health 报 coverage 与 stale
```

---

## 5. P1：工程化缺口

### P1-1 每次搜索重新加载模型（C1 已修复）

`code_rag.search.search()` 内部 `SentenceTransformer(...)`；HTTP/API 每次调用都新建。

影响：

```text
首查延迟高
显存/内存重复占用
并发搜索不稳定
```

建议：

```text
进程级模型单例
embedding cache
可选 reranker
```

### P1-2 模型与代码不匹配

默认：

```text
G:/models/bge-small-zh-v1.5
512 维
```

这是中文语义模型，不是代码检索模型。  
`code_embeddings.vector(512)` 也把维度写死，换模型需要迁移。

建议：

```text
代码/英文模型（如 bge-code / jina-code）
或至少 bge-small-en
模型名 + 维度版本化
```

### P1-3 没有增量索引（C1/C2 已增量）

C2 已加跨 snapshot 复用；同一 snapshot 仍按 content_hash 跳过。原问题：

```text
大 repo 长事务
失败整批回滚
文件删除不会清理旧 file/unit
embeddings 需手动重跑 index
```

建议：

```text
按文件 content_hash 增量
删除消失文件
批量 commit + 断点续跑
ingest -> index 任务串联
```

### P1-4 解析覆盖有限（C2 加 JS/TS）

```text
Python     tree-sitter
JS/TS      tree-sitter（C2）
Nextflow   正则块扫描
R/Rmd      正则
仍没有 Go/Java/C++/Rust/Shell/notebook
```

Python 调用解析 README 记录：

```text
calls 9,127
resolved 1,425 (15.6%)
```

即：

```text
大部分调用边 unresolved
trace/context 的调用图不完整
```

建议：

```text
先锁定支持的 3-4 种语言
补 tree-sitter / 语言服务
明确 unresolved 展示
不要假装完整调用图
```

### P1-5 trace 全量加载边（C2 已限制）

```text
SELECT * FROM code_edges WHERE library_id=%s
```

然后 Python BFS。大库会吃内存；且没有 snapshot 过滤。

建议：

```text
按 snapshot 过滤
SQL 递归/邻接查询
限制每跳边数
```

### P1-6 代码密钥与许可证（C2 已加扫描）

`code_files` 有 `is_generated/is_vendored`，但 ingest 从不设置；  
`code_sources.license` 为空；没有 secret scan。

风险：

```text
代码里的 token/密钥进入 code_units 与 embeddings
vendored/generated 代码污染结果
许可证不合规
```

建议：

```text
ingest 前 secret scan
生成/vendor 标记
license 必填/可审计
```

### P1-7 评估太小（C2 held-out file@1 0.80，未过 0.85）

```text
10 条查询
没有 held-out
没有 CI
没有 file/symbol/trace 分层指标
```

`e3_20.json` 有 20 条，但 harness 未进 CI。

建议：

```text
20 条 held-out
file_hit@1/@5、symbol_hit@1/@5、trace precision
P50/P95
每次改动跑
```

---

## 6. P2：检索与数据模型

```text
候选融合是手写权重，不是学习排序
token 只按 [a-z0-9]，camelCase/snake_case 依赖 exact
无 file-level 去重，top_k 可能全是同一文件
snippet 固定 500 字符
code_edges 没有 FK，删除 unit 后可能留脏边
code_units 没有 (library,snapshot,file,symbol) 唯一约束
health 只校验 schema version，不校验 embedding coverage/stale
manifest 仍写 alpha/skeleton，README 写 P3，文档不一致
```

---

## 7. 建议执行顺序

### C0 集成与隔离（发布门禁）

```text
code-api 进 compose
内部 token
workspace/library 校验
active snapshot
清理 lib_default
```

### C1 索引正确性

```text
增量 ingest
文件删除
ingest -> index 串联
coverage/stale health
```

### C2 检索质量

```text
共享模型
代码模型/维度迁移
file-level 去重
camelCase/snake_case 归一
20 条 held-out
```

### C3 图与产品 UI

```text
snapshot-scoped edges
SQL 邻接 trace
library ingest/status/search UI
```

---

## 8. 验收门槛

```text
E3 20 条 held-out：Hit@1 >= 0.85，Hit@5 >= 0.95
P95 search < 2s（模型已加载）
跨 workspace library -> 403
无 active snapshot 的 library -> 明确 409/空结果
embedding coverage = 100% 或 health 报 degraded
删除 library 后 code DB 无残留
```

---

## 9. 结论

```text
codeRAG 不是“没做”
它有一个能跑通的检索原型
但它不是“可发布模块”
差距在集成、隔离、快照、增量、评估
```

当前发布候选的检索/QA 不受影响；  
codeRAG 应单独按 C0-C3 收口，不应在发布说明里宣称已可用。
