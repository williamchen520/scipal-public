# CodeRAG 1M units Zoekt 压测

> 日期：2026-11-16  
> 结论：1M synthetic units 索引/查询可行；文件数仍是 I/O 瓶颈  
> 不是质量数据，只是容量测试

---

## 1. 测试设计

```text
1,000 files
每个文件 1,000 个函数
合计 1,000,000 units
源码 38.8 MB
```

为什么不是 100k files：

```text
100k files 通过 Windows bind mount
30 分钟未出 shard
瓶颈是逐文件 I/O，不是 unit 数
```

## 2. 索引

```text
zoekt-index，parallelism=4
index_seconds 32.2s
shards 1
shard size 87.1 MB
files_processed 1000
```

## 3. 查询

30 条 regex：

```text
P50 19.6 ms
P95 38.9 ms
```

查询：

```text
def\s+f_<i>_999
```

## 4. 结论

```text
1M units 的索引/查询本身可行
但“1M units 分布在 100k+ 文件”时
文件系统 I/O 会成为瓶颈
```

生产条件：

```text
Linux 本地盘
不是 Windows bind mount
按 repo 分 shard
独立索引盘
```

## 5. 重要修正

Zoekt 不接受 `re:` 前缀；接代码时已改为原始 query。

```text
regex:  直接 query
symbol: 需要 Zoekt 的 sym: 语法/字段
```

## 6. 不算什么

```text
不是 1M 真实代码库
不是质量评测
不代表 BM25/codeRAG 效果
```

## 7. 下一步

```text
1. 在 Linux 本地盘重测 100k files
2. 真实 1M units 代码库
3. shard/索引时间/P95/磁盘
4. 再决定是否服务化
```

## 8. 100k files / Linux volume 复测

```text
100,000 files
每文件 10 个函数
1,000,000 units
源码生成 29s（容器 volume）
索引 15.3s
shard 85 MB
regex P50 4.4ms / P95 28.3ms
```

结论修正：

```text
1M units + 100k files 在 Linux volume 上是可行的
之前 30min 卡住是 Windows bind mount 的逐文件 I/O
不是 Zoekt 的文件数上限
```

仍需：

```text
真实 1M 代码库（不是合成函数）
Linux 本地盘/独立索引盘
```

## 9. 当前结论

```text
Zoekt 1M units：可行
BM25 仍默认
真实质量未验证
```

## 10. 1M 真实函数复测（CoIR CodeSearchNet 多语言）

```text
Python/Java/JavaScript/Go/Ruby/PHP
1,000,000 个真实函数
5,001 个文件
源码 204.4 MB
索引 164.4s
3 shards / 573.9 MB
```

查询（50 条宽正则，平均 41 file matches）：

```text
P50 190.5 ms
P95 1,475.9 ms
```

结论：

```text
1M 真实函数可以索引
但宽正则 P95 已接近 2s
“能索引”不等于“任意正则低延迟”
```

仍不是完整仓库布局；质量未评测。
