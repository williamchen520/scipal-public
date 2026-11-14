# D 双轨制收口审计

> 日期：2026-11-14  
> 状态：通过（有 1 个默认策略需后续确认）  
> 结论：本地/在线分桶、候选持久化、自动入库、abstract fallback、全文升级、双轨展示均可用

---

## 1. 回归

```text
test_online_candidates       3
test_online_ingest           4
test_online_abstract         2
test_online_search_bridge    2
test_search_buckets          1
test_md_parser               4
test_import_lanes            7
test_paper_review            3
合计                        23 passed
```

## 2. 路由

```text
json_routes=291
app_routes=291
OK
```

## 3. 数据边界

```text
online_candidates  1
ingest_status      draft
local_paper_id     paper_import_a204bdb34cd6
online_search_runs 1
```

候选清理：

```text
删除 3 个 smoke/orphan candidate
只保留真实 Nature 候选
```

论文：

```text
abstract papers        0
abstract + sentences   0
abstract published     0
```

## 4. 验证过的链路

```text
D0  local/online 不混排
D1  candidate 幂等
D2  JATS/HTML/MD/PDF 格式选择
D3  candidate -> fetch -> stage -> ImportSession -> draft
D4  abstract-only / fulltext 同 paper_id 升级
D5  search page 200 + auto-enqueue bridge
```

## 5. 已知问题

### 5.1 search 默认 online=true

`/api/search/hybrid` 当前：

```text
use_online 默认 true
每次 query 自动入队 top 3
```

这意味着：

```text
搜索即触发外部 API + 自动入库
隐私/预算/索引污染风险
```

建议下一轮确认：

```text
A. 保持 default true
B. default false，用户显式打开“在线发现”
C. default false，只有“深度检索”模式自动入队
```

我倾向 B。

### 5.2 自动入队没有日预算硬限制

`SCIPAL_ONLINE_INGEST_TOP_N` 有，但 daily budget 还没实现。

### 5.3 candidates 与 import_sessions 的关联

目前 candidate 有 `local_paper_id`，但没有 `import_id` 字段。  
排查一次自动入库时，需要从 paper 反查 import。

## 6. 结论

```text
D 系列代码收口
双轨边界成立：
  在线只进候选
  自动只到 draft
  abstract 不当全文
  本地/在线不混分
```

## 7. 下一步

```text
1. 确认 online default 策略
2. 加 daily budget
3. candidate.import_id 可追踪
4. D6 后进入 S1 召回基线
```
