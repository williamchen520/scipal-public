# CodeRAG 产品化计划表（P0）

> 日期：2026-11-16  
> 前提：检索引擎已完成；以下只做“索引生命周期/产品化”  
> 原则：一次只推进一个 P0，不并行铺开

---

## 1. 优先级

| ID | 工作 | 验收 | 状态 |
|---|---|---|---|
| P0.1 | 接入清单 + 增量命令 | 一条命令完成 ingest→resolve→BM25 sync；可 dry-run | 完成 |
| P0.2 | 索引健康检查 | active snapshot、units、BM25、图覆盖、过期检测 | 完成 |
| P0.3 | Zoekt 自动重建 | 新 snapshot 后重建 shard；失败可回滚 | 完成 |
| P0.4 | 真实 1M 仓库 | 真实 repo 布局；索引/查询/磁盘报告 | repo 级完成；文件级阻塞 |
| P1.1 | UI 过滤/跳转 | 库/语言/path/symbol、regex、源码行 | 完成 |
| P1.2 | 反馈闭环 | query 日志、bad case、回归集 | 完成 |

## 2. P0.1 范围

```text
onboarding manifest
  library_id / repo path / url / language / ref

命令
  code_onboard.py --manifest ... --dry-run
  code_onboard.py --manifest ... --apply

步骤
  ingest
  resolve
  BM25 sync
```

不做：

```text
Zoekt 自动重建（P0.3）
新模型
微调
```

## 3. P0.1 验收

```text
1. 缺字段/路径不存在 -> 拒绝
2. dry-run 打印完整命令，不写库
3. apply 后 active snapshot 更新
4. resolve 执行
5. BM25 表 units 与 code_units 一致
6. 失败停止，不继续下一个库
```

## 4. 后续

P0.1 完成后再开 P0.2，不提前做 UI/1M。

## 5. P0.1 结果

```text
scripts/code_onboard.py
code_rag/onboarding.example.json
--dry-run 通过
--apply demo: 89 files / 179 units / BM25 90 non-file units
DSN 脱敏
BOM 兼容
```

demo 库已清理。

下一步 P0.2 健康检查。

## 6. P0.2 结果

```text
scripts/code_health.py
12 个 active snapshot 全 PASS
BM25 units 与 code_units 一致
发现并补齐 2 个 paper 库的 BM25 同步
internal coverage 0.994–1.0
```

输出：`eval/code_rag_stack/health.json`

下一步 P0.3 Zoekt 自动重建。

## 7. P0.3 结果

```text
scripts/code_zoekt_sync.py
staging -> validate -> atomic shard replace
失败恢复旧 shard
重启 zoekt 服务
```

验证：

```text
scanpy shard 重建成功
shard 名 scanpy-1.12.5_v16...
regex 查询 200
```

修正：容器内 basename 是 src，必须 `-shard_prefix_override`。

注意：P0.3 是 CLI，尚未自动挂进 onboarding。

## 8. P0.4 结果

```text
CodeSearchNet 1M 真实函数
32,357 repos / 32,356 repo files
index 38.3s / 1,926MB
P50 233.8ms / P95 1,791.8ms
```

限制：

```text
repo 级布局，不是完整文件树
没有真实 qrels
```

P0.4 只算部分完成；完整文件树另开 P0.4b。

## 9. P0.4b 文件级阻塞

```text
166,715 files / 1,630 MB 后停止
未索引
```

原因：1M functions 分布数十万文件，逐文件写入成本过高。  
详见 `CodeRAG-1M-filetree-blocker.md`。

## 10. P1.1 结果

```text
frontend/code.html
regex 模式
top_k 10/20/50
path 过滤
语言过滤
行号/score 展示
```

验证：

```text
/code.html 200
页面包含 top_k 等控件
```

未做：

```text
源码跳转：API 没有 repo URL 字段
```

## 11. P1.1 源码跳转补齐

```text
search 返回 repo_url / commit_sha / source_url
UI 显示“源码”链接
```

验证：

```text
read_h5ad
https://github.com/scverse/anndata/blob/<commit>/src/anndata/_io/h5ad.py#L241-L343
```

Zoekt file-level hits 不生成 source_url（路径含 repo 前缀）。

## 12. P1.2 结果

```text
code_rag/search_events
code_rag/search_feedback
search 返回 event_id
POST feedback
UI 结果不对/没找到/正确
scripts/code_feedback_export.py
```

验证：

```text
event_id 返回
feedback 200
bad case 导出
```

迁移：

```text
schema.sql 已加两张表
生产表已建，reader 仅授 INSERT/SELECT 这两张
```

## 13. 反馈回归闭环

```text
bad case export
-> code_feedback_to_cases.py
-> feedback_cases.json
-> per_library_eval
```

反馈 case 没有 expected_symbol 时：

```text
symbol_hit@1 = null
不伪造 symbol 指标
```

当前导出 0 条（测试数据已清理）。

## 14. P0.4b 文件级 1M 结果

```text
248,921 files / 1M functions / 2,366MB
index 322.2s / 9 shards / 2,347MB
P50 1,507.5ms / P95 6,149.6ms
```

结论：

```text
布局完成
性能不合格
```

详见 `CodeRAG-1M-filetree.md`。

## 15. P0.4c 查询收窄

```text
Zoekt API: lang:/file: 下推
code-api: language/path_filter
UI: regex 模式自动带过滤
```

验证：

```text
path_filter=preprocessing
-> 只返回 preprocessing 路径
```

修正：

```text
P0.3 repo 名必须是 /repos/<name> 挂载
不能只改 shard 前缀
```

1M 文件树 P95 未复测；只证明过滤正确，不宣称性能恢复。

## 16. P0.4c 复测记录

```text
1M 文件树重建
index 339.5s
broad/lang/file 查询
25min 未完成
停止
```

不把过滤正确当成性能恢复。

## 17. P0.4d 100k 过滤校准

```text
100k Python functions / 21,586 files
index 47.1s / 270MB
broad: P50 3,073ms / P95 3,691ms
file:src/: P50 210ms / P95 464ms
```

过滤有效，但只到 100k，不外推 1M。
