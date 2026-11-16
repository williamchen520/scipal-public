# P0.4b 文件级 1M：阻塞记录

> 日期：2026-11-16  
> 结论：未完成；文件数 I/O 是瓶颈  
> 不伪造 1M 文件树结果

---

## 1. 目标

```text
按 CodeSearchNet repository_name + func_path_in_repository
还原真实目录树
1,000,000 functions
```

## 2. 实际进度

```text
166,715 files
1,630 MB
仍在继续
停止
```

没有索引，没有查询结果。

## 3. 瓶颈

```text
1M functions 分布在数十万文件
每个 function 一次 append/open
Linux volume 也很慢
```

之前：

```text
32,356 repo-level files -> 38s index
```

文件级是另一个量级。

## 4. 结论

```text
P0.4b BLOCKED
不是 Zoekt 不能索引
是“生成几十万文件 + 逐文件写入”成本太高
```

## 5. 可选路径

```text
1. 只做 100k 文件样本，外推
2. 先聚合到 repo/目录级，再做文件级
3. 用真实仓库 clone，而不是逐 function 生成
4. 换更快的文件系统/本地 Linux
```

## 6. 当前可宣称

```text
1M repo-level：完成
1M file-level：未完成
```

## 7. 清理

临时 volume/容器已删除。
