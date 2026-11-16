# P0.4 真实 Repo 级 1M 压测

> 日期：2026-11-16  
> 数据：CodeSearchNet 原始 repository_name / func_path  
> 结论：1M 真实函数 repo 级布局可索引；完整文件树仍未验证

---

## 1. 数据

```text
CodeSearchNet train
Python/Java/JavaScript/Go/Ruby/PHP
1,000,000 functions
32,357 repositories
32,356 repo files
源码 922.5 MB
```

布局：

```text
一个 repo 一个文件
文件内保留原始 func_path 注释
```

这不是完整仓库文件树；是 **repo 级布局**。

## 2. 索引

```text
Linux Docker volume
zoekt-index -parallelism 4
38.3s
8 shards
1,926.2 MB
```

对比：

```text
合成 100k files/1M units: 15.3s / 85MB
真实 1M functions (5k files): 164.4s / 573.9MB
真实 repo-level 1M: 38.3s / 1,926MB
```

## 3. 查询

50 条宽正则，平均 40 file matches：

```text
P50 233.8 ms
P95 1,791.8 ms
```

## 4. 结论

```text
1M 真实函数 repo 级布局可索引/查询
P95 接近 1.8s，宽正则仍偏贵
完整文件树未验证
```

## 5. 限制

```text
repo 级，不是完整目录树
没有真实 query/qrels 质量评测
Windows bind mount 仍有 I/O 问题
复制到 Linux volume 后索引 38s
```

## 6. 下一步

```text
完整文件树 1M
真实仓库 clone 而不是 CodeSearchNet 聚合
查询 P95 优化
```

## 7. 清理

临时源码、索引、volume 已删除。
