# CodeRAG Zoekt Pilot 与 1M 架构

> 日期：2026-11-16  
> 决策：BM25 主检索 + Zoekt 正则/符号 + 向量辅助  
> 目标：1,000,000 units  
> Pilot：10 库索引成功

---

## 1. Pilot 结果

环境：

```text
Windows 直接编译 Zoekt 失败（unix.Umask/build tags）
Linux golang:1.27 容器构建成功
```

索引：

```text
10 个仓库
7,533 files
17,537 units（对应本地 code_units）
10 shards
115.3 MB
```

查询（warm）：

```text
normalize_total        ~215ms
func\s+normalize       ~92ms
quality control        ~35ms
```

注意：

```text
Zoekt 返回 file matches，不是 unit-level 排序
normalize_total 首先命中 docs/conf.py
所以它适合正则/符号过滤，不适合自然语言 top1
```

## 2. 结论

```text
Zoekt：保留，用于 regex/符号
BM25：默认自然语言检索
向量：辅助，不做主排序
```

不是用 Zoekt 替代 BM25。

## 3. 1M units 估算

当前：

```text
17,537 units / 7,533 files / 115.3 MB shards
```

线性外推到 1M units：

```text
约 57x
shards 约 6.6 GB
源码约 8-12 GB
```

加上模型/备份，G 盘 22GB 会紧张。  
需要：

```text
独立数据盘
或 1M 只保留索引 + 清理源码
```

## 4. 目标架构

```text
L0a BM25 / ParadeDB       自然语言/词法
L0b Zoekt                 regex / symbol / path
L1  AST unit              结构
L2  import/call 图        跨文件
L3  repo map              上下文
L4  embedding             辅助
```

查询路由：

```text
regex / path: / symbol: -> Zoekt
自然语言                  -> BM25
需要上下文                -> AST/图/repo map
语义补充                  -> embedding（可选）
```

## 5. 1M 落地条件

```text
Linux Zoekt 服务（不能依赖 Windows 二进制）
按 repo/snapshot 分 shard
索引目录独立磁盘
同步/增量策略
query timeout/健康检查
```

## 6. 不做

```text
不用 Zoekt 做自然语言排序
不把向量当主索引
不微调
不一次性拉 1M 源码
```

## 7. 下一步

```text
1. 把 Zoekt 接入 code-api（仅 regex/symbol 模式）
2. 1M 压测：shard 数、索引时间、查询 P95、磁盘
3. 索引目录独立盘
4. 再决定是否做 hybrid
```

## 8. 参考

- [Zoekt](https://github.com/sourcegraph/zoekt)
- [Sourcegraph code search](https://sourcegraph.com/docs/code-search)

## 9. 接入状态（2026-11-16）

```text
zoekt 服务：compose 已加
code-api：mode=regex/symbol -> Zoekt
library_id -> repo 白名单
查询：POST /api/code/libraries/<id>/search {"mode":"regex"}
```

生产验证：

```text
mode=regex normalize_total -> 200, ~0.64s
```

注意：

```text
Zoekt 返回 file matches，不是 unit-level 排序
normalize_total 首命中 _recipes.py
```

1M 仍未压测，不能宣称已支持。

## 10. 1M synthetic 结果

见 `CodeRAG-1M-pilot.md`。

```text
1M units / 1,000 files
index 32.2s / 87.1MB
regex P95 38.9ms
```

修正：Zoekt 不支持 `re:` 前缀，接入已改为原始 query。
