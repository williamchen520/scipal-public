# CodeRAG C1：隔离、增量、共享模型

> 日期：2026-11-15  
> 状态：C1 完成（同一 snapshot 增量；跨 commit 仍全量）  
> 结论：workspace 校验、active snapshot、共享模型、coverage health 可用

---

## 1. workspace -> library

### HTTP code API

```text
X-SCIPAL-Internal-Token   必填（未配置 SCIPAL_INTERNAL_TOKEN 时服务返回 503）
X-SCIPAL-Workspace-Id     library 路由默认必填（显式 0 才关闭）
```

校验：

```text
core.libraries(library_id).workspace_id == header workspace
不匹配 -> 403
```

主应用代理自动带 workspace header。

### MCP

```text
SCIPAL_CODE_WORKSPACE_ID 需配置
未设置 -> code API 默认拒绝 library 请求
设置 -> 每次 code_search/context/trace/status 校验
```

生产验证：

```text
无 workspace -> 403
ws_default   -> 200
```

## 2. active snapshot

```text
code_snapshots.is_active
唯一 active 索引
ingest 自动切 active
search 默认 active
```

生产：

```text
lib_2c5709b07c77 -> snap_3032a678bf81fc1e
```

## 3. 增量 ingest

```text
--full 可强制全量
否则同一 snapshot 内：
  content_hash 未变 -> skip
  变更文件 -> 删除旧 units/edges，重解析
  消失文件 -> 删除 file/units/edges
```

验证：

```text
第一次 units=1 skipped=0
修改后 units=1 skipped=0
未修改再跑 units=0 skipped=1
```

限制：

```text
commit 改变 -> snapshot_id 改变 -> 仍全量
跨 snapshot 复用未实现（C2）
```

## 4. 共享 embedding 模型

```text
code_rag.search.get_model()
进程级单例 + lock
不再每次 search 加载 SentenceTransformer
```

## 5. health coverage

```text
units / indexable_units
active_snapshots
missing_embeddings
embedding_coverage
degraded
ok = schema ok AND missing=0
```

实测：

```text
libraries 4
units 2595
indexable_units 2120
missing_embeddings 0
embedding_coverage 1.0
degraded false
```

## 6. 数据

```text
lib_default 已清理
4 个未 embedding R units 已补
```

## 7. 仍未完成（C2/C3）

```text
跨 snapshot 增量复用
parser/resolver 覆盖
secret scan / license
file-level 去重
held-out 评估
trace 性能
```

## 8. 文件

```text
code_rag/authz.py
code_rag/api.py
code_rag/search.py
code_rag/service.py
code_rag/ingest.py
routes/code_libraries.py
mcp_server/code_server.py
```
