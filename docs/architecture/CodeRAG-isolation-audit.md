# CodeRAG 物理隔离与 workspace 审计

> 日期：2026-11-16  
> 结论：数据存储分库；code-api 已收敛为最小 DSN  
> 仍有一个设计性例外：code-api 只读 core 的 `libraries` 做 workspace 校验

---

## 1. 存储隔离

| 存储 | 内容 | 服务 |
|---|---|---|
| `scipal_core` | auth / libraries / audit | app |
| `scipal_code` | code_rag units/edges/feedback | code-api |
| `scipal_rebuild` | corpus | app |
| `scipal_g0` (ParadeDB) | `code_units_bm25` | code-api |

验证：

```text
current_database()
  scipal_core
  scipal_code
  scipal_rebuild
  scipal_g0
```

没有共享表；code-api 不写 core/corpus。

## 2. 服务隔离

```text
app
  -> /api/code/* same-origin proxy
  -> workspace auth
  -> library registry

code-api
  -> code_rag schema only
  -> BM25 DB only

zoekt
  -> regex/symbol shards only
```

code-api 端口 `5010` 只 `expose`，不对 host 发布。

## 3. 修复的两个实际漏洞

### 3.1 `/api/code/libraries` 未按 workspace 过滤

之前：

```text
code service 返回全部 code libraries
proxy 直接透传
-> 可能看到其他 workspace 的库
```

修复：

```text
app 用 core library registry 过滤
只返回当前 workspace + kind=code
```

验证：

```text
12 code 库 -> app 只返回 10 个已注册库
```

### 3.2 code-api 通过 env_file 拿到全部 DSN

之前：

```text
SCIPAL_PG_ADMIN_DSN
SCIPAL_PG_CORPUS_DSN
SCIPAL_AUTH_DSN
...
```

修复：

```text
移除 env_file
只注入：
  SCIPAL_CODE_READ_DSN
  SCIPAL_CODE_BM25_DSN
  SCIPAL_CORE_DSN (read-only)
  SCIPAL_INTERNAL_TOKEN
  Zoekt URL / repo map
```

验证：

```text
code-api 无 SCIPAL_PG_* / SCIPAL_AUTH_DSN
```

## 4. 设计性例外

code-api 需要判断：

```text
library_id 属于哪个 workspace
```

当前 `code_rag/authz.py` 读 core 的 `libraries` 表，所以 code-api 持有：

```text
scipal_core_reader
只 SELECT libraries
```

这不是“完全零跨库”，是**最小权限读**。  
如果要求 code-api 完全不能碰 core，需要：

```text
把 workspace 映射同步到 scipal_code
authz 只读 code DB
```

这是下一步可选加固。

## 5. 仍未覆盖

```text
MCP code server 的 workspace 强制
代码库 registry 与 code source 的一致性
审计日志导出
```

## 6. 结论

```text
数据是分库的
服务是分开的
workspace 列表泄漏已修
DSN 收敛已做
code-api 仍可只读 core libraries（设计例外）
```

不能说“绝对物理零接触”，但可以说：

```text
默认路径不跨库写
跨库读只有 workspace 校验这一处
```
