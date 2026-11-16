# P0.4d 100k 文件树：过滤收益校准

> 日期：2026-11-16  
> 结论：过滤显著降低 100k 文件树查询延迟  
> 1M 未复测，不外推

---

## 1. 数据

```text
CodeSearchNet Python
100,000 functions
21,586 files
index 47.1s
270.2 MB / 1 shard
```

## 2. 查询

10 条/组，宽正则：

| 查询 | P50 | P95 | avg files |
|---|---|---|---|
| broad `def\s+[a-z_]+` | 3,073 ms | 3,691 ms | 50 |
| `file:src/` + same | **210 ms** | **464 ms** | 50 |

过滤收益：

```text
P50 ~14.6x
P95 ~8.0x
```

## 3. 说明

```text
这是 100k Python 文件树
不是 1M
lang:python 未单独验证（数据全 Python）
```

## 4. 结论

```text
过滤是对的
文件数/匹配面是主因
1M 仍需真实分片/查询策略，不能直接外推
```

## 5. 清理

临时 volume/index 已删除。
