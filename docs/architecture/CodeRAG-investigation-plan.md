# CodeRAG 调查表与执行计划

> 日期：2026-11-15  
> 原则：只采纳有公开来源的做法；不把开发集当 held-out；不降低门槛

---

## 表 1：外部方案调查矩阵

| 方案 | 公开机制 | 来源 | 采纳 | 不采纳 | 对应 SciPal 缺口 |
|---|---|---|---|---|---|
| GitHub Blackbird | 专用代码搜索索引，trigram/正则/符号检索 | [GitHub Blog](https://github.blog/engineering/architecture-optimization/the-technology-behind-githubs-new-code-search/) | 独立符号/词法层 | 不复制其闭源索引格式 | 当前只有 trigram 表 + 手写 boost |
| Sourcegraph Cody | code graph + 搜索 + 语义上下文 | [Sourcegraph Docs](https://sourcegraph.com/docs/cody/core-concepts/context) | 图扩展、跨文件关系 | 不假设已有 SCIP 级精度 | Python call edge 仅 15.6% |
| Cursor | 代码库索引 + Merkle 同步 + embedding | [Cursor Blog](https://cursor.com/blog/secure-codebase-indexing) | 增量同步、索引新鲜度 | 不复制其托管索引/路径混淆 | snapshot 复制已有，缺 branch/持续同步 |
| Aider repo map | tree-sitter 定义/引用 → 图排序 → token budget | [Aider Docs](https://aider.chat/docs/repomap.html) | 仓库地图、按预算选文件 | 不把 repo map 当唯一检索 | 只有 top-k 单元，没有文件级地图 |
| Continue | embedding + full-text + 可配置 rerank | [Continue Docs](https://docs.continue.dev/guides/custom-code-rag) | 混合检索分层 | 不直接套通用 reranker | candidate/feature 弱，rerank 失败 |
| Greptile | graph-based codebase context | [Greptile Docs](https://www.greptile.com/docs/how-greptile-works/graph-based-codebase-context) | 图上下文 | 不假设其评测可迁移 | trace 有，但图不完整 |
| CodeRAG-Bench | 代码检索基准；检索非单调增益 | [ACL Anthology](https://aclanthology.org/2025.findings-naacl.176/) | 按任务/来源分层评估 | 不只看单一 R@10 | 目前只有 20 条小集 |
| RepoBench | 仓库级补全/跨文件基准 | [arXiv](https://arxiv.org/abs/2306.03091) | 跨文件评测 | 不把单文件符号题当全部 | 缺跨文件任务集 |

## 表 2：SciPal 差距与工程项

| ID | 差距 | 当前证据 | 目标 | 工程项 | 验收 | 优先级 |
|---|---|---|---|---|---|---|
| S1 | 无独立符号索引 | `LIKE '%token%'` + 手写 boost | normalized symbol exact/prefix | `code_symbols` 表 + `symbols.py` | 单 token 精确符号 Top1 | P0 |
| S2 | 无 repo map | 仅 top-k unit | 文件级图排序 + token budget | `repomap.py` + API/CLI | 输出可复现 map | P0 |
| S3 | 图覆盖低 | Python calls resolved 15.6% | import/call 边更完整 | resolver 改进 | 边覆盖率提升并有测试 | P1 |
| S4 | 跨文件评测弱 | 20 条单库/跨库 | RepoBench/CodeRAG-Bench 子集 | 评测脚本 | 固定 held-out + 分层指标 | P1 |
| S5 | 通用 reranker 失败 | file@1 0.35 | 代码感知 rerank | 特征/训练 | 不劣于基线再上线 | P2 |
| S6 | 跨库泛化差 | nf-core file@1 0.75 | 两库均过门 | 符号+图+评测 | file@1 ≥0.85, file@3 ≥0.95 | P0/P1 |
| S7 | 索引新鲜度 | snapshot 复制 | branch/持续同步 | 增量任务 | 新 commit 自动 active | P2 |
| S8 | secret/license | C2 已加 | 保持 | 回归 | 扫描/许可证测试 | 保持 |

## 表 3：执行计划

| 阶段 | 交付 | 验收 | 状态 |
|---|---|---|---|
| P0-A | `code_symbols` schema + ingest/backfill | 精确/前缀符号查询 | 完成 |
| P0-B | `repomap.py` 图排序 + token budget | CLI/API 输出 | 完成 |
| P0-C | 符号层接入 search | 单 token 符号 Top1，不劣化现有 | 完成，指标未提升 |
| P1-A | resolver 覆盖 | 边覆盖提升 | 完成（import 525 / cross-file 1388） |
| P1-B | 跨库 held-out | file@1 ≥0.85 / file@3 ≥0.95 | 未过（0.75） |
| P2-A | query-aware repo map | 查询相关文件置顶 | 完成（map 0.65） |
| P2-B | 代码感知 reranker | 相对基线提升 | 否决（hard set 0.40 < 0.45） |
| P2-B | 持续索引 | 新 commit 自动 active | 后续 |

### 本轮 P0 验收

```text
1. code_symbols 可重建、可查询          PASS (2595)
2. normalize: read_10x_mtx / FASTP     PASS
3. repomap 文件级排名 + budget         PASS (max_tokens=300)
4. search 接入符号层                   PASS
5. 全量测试通过                        PASS (1289)
6. 独立评估不劣化                      PASS (crosslib 0.75 不变)
```

### P0 结果

```text
subsample       -> subsample
read 10x mtx    -> read_10x_mtx
crosslib        -> file@1 0.75（未提升）
```

结论：

```text
符号索引/Repo Map 是正确基础设施
但单靠它们没有解决跨库语义查询
下一轮 P1 做 resolver + 跨文件评测
```
