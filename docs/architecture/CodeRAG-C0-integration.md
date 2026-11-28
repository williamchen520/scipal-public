# CodeRAG C0：集成与隔离

> 日期：2026-11-15  
> 状态：C0 完成；C1–C3 仍待做  
> 结论：code-api 进入 compose，内部 token + active snapshot + 最小 UI 可用

---

## 1. 已完成

### 1.1 code-api 部署

```text
compose service: code-api
image: scipal-app:latest
command: python -m code_rag.api --port 5010
entrypoint: []
expose: 5010（不发布宿主端口）
```

主应用：

```text
SCIPAL_CODE_API_URL=http://code-api:5010
```

### 1.2 内部 token

```text
code-api 校验 X-SCIPAL-Internal-Token
主应用代理自动附带
未配置 token 时仅允许本地开发
```

### 1.3 active snapshot

```text
code_snapshots.is_active
唯一 active 约束
ingest 自动切换 active
search(snapshot_id="") 使用 active
无 active -> 空结果
```

### 1.4 数据清理

```text
lib_default（临时路径测试数据）已从 scipal_code 删除
```

### 1.5 最小 UI

```text
frontend/code.html
index.html -> 代码检索
```

调用：

```text
POST /api/code/libraries/<id>/search
```

### 1.6 模型路径

```text
code-api 挂载 G:/models -> /code-models
SCIPAL_CODE_EMBED_MODEL=/code-models/bge-small-zh-v1.5
SCIPAL_CODE_DEVICE=cpu
```

## 2. 验证

本地/生产代理：

```text
login ui_admin -> 200
code status     -> 200
code search     -> 200
hits: normalize_total, test_normalize_total...
```

active snapshot：

```text
lib_2c5709b07c77 -> snap_3032a678bf81fc1e
```

数据：

```text
libraries 4
units 2595
```

## 3. 仍未解决

```text
code API 只验证 internal token，不验证 workspace
MCP 仍是 library_id 直连
搜索仍每次加载模型
无增量索引
parser/resolver 覆盖有限
无 secret scan / license
评估仍只有 smoke
```

这些属于 C1–C3，不在 C0。

## 4. 文件

```text
code_rag/schema.sql
code_rag/ingest.py
code_rag/search.py
code_rag/api.py
routes/code_libraries.py
deploy/docker-compose.yml
frontend/code.html
frontend/index.html
```
