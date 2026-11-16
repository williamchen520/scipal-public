# P0.4b 1M 文件树：完成但性能不合格

> 日期：2026-11-16  
> 结论：1M 真实函数文件树可索引；查询 P95 6.15s，不合格  
> 不伪装成“1M 仓库就绪”

---

## 1. 数据

```text
CodeSearchNet 原始 repo/path
1,000,000 functions
248,921 files
source 2,366 MB
```

生成：

```text
按 path 内存分组
每文件只写一次
Linux volume
595s
```

## 2. 索引

```text
zoekt-index -parallelism 4
322.2s
9 shards
2,347 MB
```

## 3. 查询

50 条宽正则，平均 42 file matches：

```text
P50 1,507.5 ms
P95 6,149.6 ms
```

## 4. 对比

| 布局 | 文件数 | 索引 | shards | P50 | P95 |
|---|---|---|---|---|---|
| repo-level 1M | 32,356 | 38.3s | 8 | 234ms | 1.79s |
| file-level 1M | 248,921 | 322.2s | 9 | 1.51s | 6.15s |

## 5. 结论

```text
文件级 1M 布局完成
查询性能不合格
不是“能索引”就等于“能用”
```

可能原因：

```text
文件数 25 万
小文件多
宽正则匹配面大
Zoekt mmap/磁盘随机读
```

## 6. 不宣称

```text
不宣称 1M 文件树生产可用
不宣称 P95 达标
不把 322s 索引当作常规
```

## 7. 下一步

```text
1. 真实 clone 仓库，而不是函数聚合
2. 减少文件数/分片策略
3. 查询收窄（symbol/path 先过滤）
4. 再决定是否需要 Zoekt 集群
```

## 8. 清理

临时 volume、索引、容器已删除。

## 9. 查询过滤复测（未完成）

```text
重建 1M 文件树
248,921 files
index 339.5s / 2,347MB
broad + lang:python + file:src/
25 分钟未完成
停止
```

结论：

```text
过滤语法正确（小索引验证）
1M 文件树过滤后 P95 未测出
不宣称性能恢复
```

## 10. 1M 过滤复测（5 条/组）

```text
broad:        P50 4234.1ms / P95 4998.5ms
lang:python:  P50 3101.2ms / P95 3217.8ms
file:src/:    P50 1240.1ms / P95 1332.8ms
```

过滤有效，但：

```text
P95 仍 >1s
1M 文件树仍不生产就绪
5 条样本只做量级判断
```
