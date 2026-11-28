# CodeRAG P0 执行计划

> 日期：2026-11-16  
> 依据：`CodeRAG-gap-audit.md`  
> 原则：一次只做一个 P0；先 API 后 UI；不改排序模型

---

## 1. 计划表

| ID | 工作 | 验收 | 状态 |
|---|---|---|---|
| P0.1.1 | 库列表 API | 返回 active snapshot/units/coverage | 完成 |
| P0.1.2 | 文件树 API | 按 library/snapshot 返回 paths | 完成 |
| P0.1.3 | 符号大纲 API | 按 path 返回 symbols/lines | 完成 |
| P0.1.4 | UI 文件树/大纲 | 选库→树→符号→检索 | 完成 |
| P0.2 | context pack API | unit 上下文/预算/邻接 | 完成 |
| P0.3 | Git 自动同步 | commit→index→health→回滚 | 完成 |
| P0.4 | query parser | re/path/lang/sym 路由 | 完成 |
| P1.1 | 回答层 | 证据引用/拒答 | 完成 |
| P1.2 | 反馈回归 gate | bad case 进 CI | 完成 |
| P2 | 1M/监控 | 未定 | 不做 |

## 2. P0.1 范围

```text
GET /api/code/libraries
GET /api/code/libraries/<id>/tree
GET /api/code/libraries/<id>/outline
UI 左侧文件树
UI 右侧符号大纲
```

不做：

```text
context pack（P0.2）
git 自动同步（P0.3）
回答层
```

## 3. P0.1 验收

```text
1. 库列表能选库
2. 文件树可展开
3. 点击文件显示符号
4. 点击符号填入 query 并检索
5. 不跨库泄漏
6. 1313+ tests OK
```

## 4. P0.1 结果

```text
GET /api/code/libraries
GET /api/code/libraries/<id>/tree
GET /api/code/libraries/<id>/outline
UI 库下拉/文件树/符号大纲
```

验证：

```text
12 库
anndata 118 文件
h5ad.py 15 符号
点击符号回填 query
```

## 5. P0.2 结果

```text
GET /api/code/libraries/<id>/context
target_text / imports / neighbors / edges
source_url
max_tokens 预算
```

验证：

```text
read_h5ad
target_text 有
imports 23
neighbors 3
max_tokens=200 -> tokens_est 78
```

## 6. P0.3 结果

```text
scripts/code_git_sync.py
fetch -> commit compare -> ingest -> resolve
-> BM25 sync -> Zoekt atomic -> health
失败恢复旧 shard + active snapshot
```

验证：

```text
scanpy 当前 commit
dry-run: skip same commit
apply: skip same commit
```

未验证：

```text
新 commit 全链路
失败回滚实跑
```

## 7. P0.4 结果

```text
re:   -> Zoekt regex
path: -> path filter
lang: -> language filter
sym:  -> content regex（不是精确符号索引）
默认  -> BM25 + map
```

验证：

```text
lang:python read h5ad
path:preprocessing ... (无匹配时为空)
re:...
sym:read_h5ad
```

注意：Zoekt 当前版本不支持 sym: 字段，sym: 只是内容匹配。

## 8. P1.1 回答层

```text
POST /api/code/libraries/<id>/answer
检索 top-k
-> evidence E1..En
-> LLM 仅基于证据
-> 引用校验
-> 不合法则抽取式
-> 无证据拒答
```

验证：

```text
read h5ad -> llm mode / 3 citations
```

边界：

```text
只校验引用 ID
不能证明每句都无幻觉
```

## 9. 隔离修复

```text
/api/code/libraries 按 workspace 过滤
code-api 移除 env_file，只注入 code/BM25/core-read
scipal_core_reader 只 SELECT libraries
```

详见 `CodeRAG-isolation-audit.md`。

## 10. 多租户冻结

```text
当前不做绝对零跨库
记录解冻条件/迁移/回滚
```

详见 `CodeRAG-multitenancy-freeze.md`。

## 11. P1.2 反馈 gate

```text
scripts/code_feedback_gate.py
bm25 vs bm25_map 同批 bad case
candidate file@1 >= baseline
空集 -> SKIP，不算 PASS
```

验证：

```text
空集: SKIP
1 条样例: baseline 0.0 -> candidate 1.0
```

真实反馈数据仍为 0；gate 机制已可用。

## 12. P0.3 新 commit 全链路实测

```text
临时 git repo + 临时 library
commit1: 1 function -> BM25 1
commit2: 2 functions -> BM25 2, shard 替换
commit3 + 故意坏 restart:
  ingest/resolve/BM25 成功
  Zoekt restart 失败
  -> active 回 commit2
  -> BM25 回 2
  -> shard 恢复 2079 字节
  -> health PASS
```

发现并修复：

```text
原回滚只恢复 snapshot/shard
没有恢复 BM25 行
-> 失败回滚后 health 0 != 2
修复：rollback 时 sync prev snapshot BM25
```

demo 已清理。

## 13. P1.2 真实 gate（200 cases）

```text
cases: 200
baseline bm25:      file@1 0.670 / file@3 0.790
candidate bm25_map: file@1 0.835 / file@3 0.900
status: PASS
```

不是空集 SKIP。  
输出：`eval/code_rag_stack/per_library_20_gate.json`

## 14. 1M 过滤复测

```text
broad P50 4234ms
lang:python P50 3101ms
file:src/ P50 1240ms
```

过滤有效，但仍 >1s；1M 文件树不生产就绪。

## 15. 版本/环境能力（待排期）

```text
E0 采集 Python/R/NF manifest
E1 search/answer 带 version/ref
E2 Python 沙箱 pytest
E3 R renv 沙箱
E4 Nextflow 容器
E5 多版本矩阵
```

现在只做 E0/E1；执行沙箱等真正生成代码再上。
