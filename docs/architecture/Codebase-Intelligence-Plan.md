# Codebase Intelligence 计划表

> 日期：2026-11-16  
> 目的：让 125k 行 / 298 路由的代码库可验证、可查询、可追责  
> 原则：不先大重构；先让结构可检查

---

## 1. 问题

```text
Python 文件      1102
Python 行数      125,923
route+method     298
blueprint 注册   31
文档             642
```

人脑无法同时掌握全局与细节。  
当前主要风险不是 Git，而是：

```text
路由清单靠手写 -> 漂移
跨层 import 无检查 -> 边界腐化
模块职责靠文档 -> 过期
```

---

## 2. 分层计划

| 阶段 | 工作 | 产出 | 状态 |
|---|---|---|---|
| P0.1 | 路由清单自动生成 | `generated/routes.json/md` | 完成 |
| P0.2 | import 边界检查 | `check_import_boundaries.py` | 完成 |
| P0.3 | 模块地图/所有权 | `module-map.md` | 完成 |
| P0.4 | CI/本地门禁 | 命令接入 | 完成 |
| P1 | SciPal 自索引 | code library | 完成 |
| P2 | 变更影响分析 | changed files -> tests | 完成 |
| P3 | 大文件拆分 | 完成 |

---

## 3. P0.1 路由清单

目标：

```text
Flask url_map -> routes.json + routes.md
不再靠人抄 298 条
```

命令：

```bash
python scripts/export_routes.py --write
python scripts/export_routes.py --check
```

验收：

```text
routes.json 覆盖所有非 static 路由
--check 与 ARCHITECTURE.json 一致
新路由未登记 -> check 失败
```

---

## 4. P0.2 import 边界

规则：

```text
code_rag/*   不得 import routes / services / api_server
services/*   不得 import routes / api_server
routes/*     可以 import services / code_rag
build_db/*   不得 import routes / services
```

命令：

```bash
python scripts/check_import_boundaries.py
```

验收：

```text
0 violation
有 allowlist 时逐条注明原因
新增违规 -> 失败
```

---

## 5. P0.3 模块地图

```text
模块 | 职责 | 入口 | 允许依赖 | 禁止依赖 | owner
```

不写实现细节，只写边界。

---

## 6. P1 自索引

```text
SciPal repo -> code library
问：路由在哪注册
问：谁调用这个 service
问：改这个函数影响哪些测试
```

---

## 7. P2 变更影响

```text
changed files
  -> import graph
  -> affected modules
  -> affected routes
  -> selected tests
```

先报告，不强制。

---

## 8. P3 拆分

候选：

```text
review_generator.py   121 KB
papers_actions.py      62 KB
build_database.py      56 KB
```

原则：

```text
先有边界检查
再拆
不改变行为
```

---

## 9. 非目标

```text
不做全库重写
不做形式化架构证明
不追求 100% 测试覆盖
```

---

## 10. 验收总表

```text
[ ] routes.json/md 可重建
[ ] export --check 通过
[ ] import 0 violation
[ ] module-map 有 owner
[ ] 命令写进开发流程
```

## 11. P0 实施结果

```text
routes.json/md: 298 route+method
export_routes --check: OK
import boundaries --strict: 0 violation
module-map: 7 层边界
tests: 3 passed
```

使用：

```bash
python scripts/export_routes.py --write
python scripts/export_routes.py --check
python scripts/check_import_boundaries.py --strict
```

下一步：P0.4 把这两条命令接进本地/CI 门禁。

## 12. P0.4 门禁

```text
.github/workflows/arch-guard.yml
  validate_arch
  export_routes --check
  check_import_boundaries --strict

.github/workflows/pr.yml
  check_import_boundaries --strict

scripts/local_gate.ps1
  boundaries + routes
```

本地：

```powershell
.\scripts\local_gate.ps1
```

## 13. P1 自索引结果

```text
library_id: lib_scipal_self
files:      1105
units:      8219
BM25 units: 7115
edges:      61855
health:     PASS coverage=0.9993
```

验证：

```text
tree/outline/search/context/answer 可查自己
scripts/export_routes.py 可被定位
```

修复：

```text
files_for 未跳过 venv/site-packages/node_modules
-> 自索引会扫整个虚拟环境
```

Zoekt 暂未接；BM25/bm25_map 足够 P1。

## 14. P2 变更影响

```text
scripts/impact_analysis.py
git diff -> AST import graph -> reverse dependents
-> affected modules/tests/routes
```

实测：

```text
base 9098864
changed=4 modules=4 tests=3 routes=0
```

规则：

```text
只报告，不强制
routes 只从 routes.* 推断，避免 code_rag.ingest 误报
```

## 15. P3 拆分分析

```text
先拆 routes/papers_actions.py
暂不拆 review_generator.py
暂不拆 build_database.py
```

详见 `Large-File-Split-Analysis.md`。

## 16. P3.1 第一刀

```text
routes/papers_actions.py -> routes/papers_actions_review.py
迁出 10 条：
  review GET/POST
  publish POST
  annotations POST/PATCH/DELETE
  external-ids GET
  enrich POST
  references GET
  citations GET
```

验证：

```text
json_routes=298 app_routes=298
1334 tests OK
```

剩余 35 条按 reader/parse/native/PDF 分组继续。

## 17. P3.1 第二刀

```text
routes/papers_actions_reader.py
迁出 21 条：
  outline/paragraphs/sentences
  code links/libraries
  data-flow/modules/replication
  section/federated/html/pdf/jats/sources
  analysis/evidence
```

```text
papers_actions.py 1141 -> 927
papers_actions_reader.py 241
json_routes=298 app_routes=298
1334 tests OK
```

剩余 14 条：parse/PDF/import/supplementary/trace。

## 18. P3.1 完成

```text
45/45 路由已分组
routes/papers_actions.py        107 行（组装）
routes/papers_actions_review.py 156
routes/papers_actions_reader.py 241
routes/papers_actions_local.py  844（parse/PDF，后续 P3.1b）
```

验证：

```text
json_routes=298 app_routes=298
violations=0
1334 tests OK
```

下一步：

```text
P3.1b 继续拆 local（parse vs PDF/supplementary）
P3.2 review_generator 特性测试
```

## 19. P3.1b parse 段

```text
routes/papers_actions_parse.py 313 行
routes/papers_actions_context.py 共享上下文
papers_actions_local.py 844 -> 507
```

```text
json_routes=298 app_routes=298
1334 tests OK
```

local 剩余 PDF/supplementary/trace，下一刀继续。

## 20. P3.1b 完成

```text
papers_actions.py               108  组装
papers_actions_local.py          21  组合
papers_actions_parse.py         313
papers_actions_pdf.py            37
papers_actions_supplementary.py 264
papers_actions_annotations.py    89
papers_actions_trace.py         125
papers_actions_context.py        22
```

```text
45/45 路由
json_routes=298 app_routes=298
violations=0
1334 tests OK
```

下一步 P3.2：review_generator 特性测试。

## 21. P3.2 review_generator 特性测试

```text
tests/test_review_generator_characterization.py
7 tests:
  2-gram
  ref ranges
  short id remap
  per-paper evidence limit
  split/link unknown ids
  auto-cite overlap
  assign papers/outline
```

不初始化 LLM，不碰 DB。

## 22. P3.3 build_database 回归

```text
tests/test_build_database_characterization.py
7 tests: section/paragraph/title/ID/DOI/filename/journal/fig refs
```

发现并修复：

```text
extract_doi_from_filename 年份 023 是三位
suffix 含连字符
旧 regex 返回 None
```

主流程 `build_database()` 仍未测；需 docling/输入 PDF，下一步再补。

## 23. Docling 最小 PDF 回归

```text
tests/test_docling_minimal_pdf.py
默认 skip
SCIPAL_DOCLING_TEST=1 时运行
生成最小文本 PDF -> docling -> markdown 含 STAT1
```

实测：

```text
1 test OK, 125s
```

主流程 `build_database()` 仍未测；它硬编码 cuda，需单独处理。

## 24. P3.3 完成

```text
build_database(..., device="")
  SCIPAL_DOCLING_DEVICE 默认 cpu
  SCIPAL_DOCLING_THREADS 默认 4
```

```text
tests/test_build_database_pipeline.py
  opt-in
  最小 PDF -> 整条 legacy 入库
  papers=1, paragraphs>0
  87s
```

默认测试：

```text
1350 tests OK (skipped=22)
```

## 25. review_generator 拆分

```text
review_generator.py  2513 -> 1343
paper_assignment.py   626
review_citation.py    139
review_render.py      456
```

```text
ReviewGenerator(ReviewCitationMixin, ReviewRenderMixin)
paper assignment re-exported for compatibility
1334+ tests OK
```

剩余本体仍有 generate/outline/write_draft；下一刀可拆 draft，但先停。

## 26. review_generator draft 拆分

```text
review_generator.py  1343 -> 730
review_draft.py       501
review_prompts.py     149
review_citation.py    139
review_render.py      456
paper_assignment.py   626
```

```text
ReviewGenerator(ReviewDraftMixin, ReviewCitationMixin, ReviewRenderMixin)
prompts 独立
assignment re-export 保持
1350 tests OK
```
