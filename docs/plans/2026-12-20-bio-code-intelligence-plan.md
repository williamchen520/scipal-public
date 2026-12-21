# 生信 Code Intelligence 工作台计划表

> 日期：2026-12-20  
> 状态：已完成（C0-C11，2026-12-21）  
> 目标：SciPal 拥有独立于具体大模型的生信代码分析、重写和治理工作台  
> 关系：复用现有 CodeRAG / CodeAuthoring / CodeWorkspace / Sandbox / Audit；不重复建设索引和审批链

---

## 1. 定位

这不是“给大模型一个更长的代码提示词”，而是：

```text
SciPal-owned Code Intelligence Workbench
  = 代码事实层
  + 包级导航图
  + 只读分析工具
  + 受限上下文供给
  + 可验证重构计划
  + 多语言 sandbox
  + 生信领域规则
  + 审计与人工门禁
```

模型可以替换：

```text
local model / DSH ACP / 其他 provider
  -> 都通过同一个 CodeAuthoringProvider port
  -> 都只能调用同一套代码分析工具
  -> 都必须经过同一套 sandbox、规则、审批和审计
```

原则：

```text
模型不拥有事实
工具负责查询，图谱负责结构，sandbox 负责验证
模型负责规划、综合和生成候选
人类负责批准
```

## 2. 不做的事

```text
不把整个包塞进模型上下文
不让 provider 直接读数据库或改生产代码
不依赖某一个具体大模型或某一个 agent runtime
不让模型自己宣称“测试通过”或“行为等价”
不绕过既有 CodeWorkspace / sandbox / approval / audit
不把通用代码 RAG 等同于包级理解
```

## 3. 当前已有基础

```text
CodeRAG
  单元/文件检索、repo map、上下文、trace、import 图
  Python / R / Nextflow 等代码索引
  版本元数据与环境记录

CodeAuthoring
  analyze / propose / propose_tests / repair
  CodeProposal 只生成候选，不直接写生产代码

CodeWorkspace / CodeDerivation
  candidate -> sandbox attestation -> freeze
  -> 人工审批 -> ToolRelease

Sandbox
  Docker 隔离、只读、无网络、资源限制
  sandbox worker 签名测试结果

治理
  CodeProposal / parameter / code / evidence digest
  approval / freeze / ToolRelease / audit chain
```

当前短板：

```text
PackageProfile 未成为正式模型
PackageGraph 仍偏 unit-level
CodeAnalysis 的依赖/许可证/SBOM/输入输出字段未充分填充
没有结构化 RefactorPlan
sandbox 测试入口主要是 Python unittest
缺少 BioCodeRules 和 package-level benchmark
Code Workbench 还缺少包级图谱、影响面和 diff 视图
```

## 4. 计划表

| ID | 工作项 | 交付物 | 依赖 | 优先级 | 状态 | 验收标准 |
|---|---|---|---|---|---|---|
| C0 | PackageProfile v0 | 包级 profile：manifest、version、entrypoint、public API、依赖、环境、测试、license、SBOM | 现有 CodeRAG / source metadata | P0 | [x] 已完成 | 能从 Python / R / Nextflow 包生成结构化 profile；结果绑定 snapshot/version；不调用 LLM |
| C1 | PackageGraph v0 | package/module/file/symbol/import/call/API/test 静态图；动态补边由 C5 接入 | C0、现有 code graph | P0 | [x] 已完成 | 可按包/版本查询 callers、callees、tests、public API；每条边有 evidence 和 snapshot |
| C2 | Tool Gateway + Context Composer | 只读工具集：package_profile、package_tree、symbol_search、symbol_context、callers、callees、public_api、test_map、dependency_graph、refactor_impact、package_diff | C0、C1 | P0 | [x] 已完成 | 模型只能拿到受限证据；禁止整包硬吃；每份输出带 unit/path/line/version/hash；超预算自动摘要 |
| C3 | RefactorPlan v0 | 结构化计划：split / move / rename / delete / shim / import rewrite / manifest change / test plan | C1、C2 | P0 | [x] 已完成 | 对样品包能生成拆包计划；列出影响面、兼容层和测试清单；不直接改生产文件 |
| C4 | Compatibility Gate v0 | API diff、行为测试、golden output、兼容性判定 | C3、sandbox | P0 | [x] 已完成 | 能区分兼容/破坏性修改；测试和 API diff 结果可审计；失败不得晋升 |
| C5 | 多语言 Sandbox | Python/R/Nextflow 测试命令、环境锁定、多版本矩阵、签名 attestation | 现有 sandbox | P0 | [x] 已完成 | R testthat、Nextflow test 和 Python 测试可运行；结果绑定 snapshot/code digest |
| C6 | BioCodeRules v0 | 生信代码规则集：manifest、API、环境、测试、数据契约、可复现性、license、security | C0、C1、C5 | P1 | [x] 已完成 | 每条规则给出 PASS/FAIL/N/A + evidence；拆包前强制执行适用规则 |
| C7 | Code Workbench UI | 包图谱、影响面、RefactorPlan、API diff、test report、approval 视图 | C1-C4 | P1 | [x] 已完成 | 人可以在 UI 中查看包结构、改动影响和验证结果并批准/驳回 |
| C8 | Provider Port / Adapters | 统一 CodeAuthoringProvider；local、DSH ACP、tool_gateway、其他模型可选接入 | 现有 provider port | P1 | [x] 已完成 | 换 provider 不改工具、规则、sandbox 或审批链；provider 无生产写权限 |
| C9 | 审计与治理扩展 | 分析、图查询、RefactorPlan、API diff、兼容性门禁、人工决定进入审计链 | 现有 audit chain | P1 | [x] 已完成 | 能追溯“谁看了什么证据、生成什么计划、用什么验证、谁批准” |
| C10 | Benchmark / Evaluation | 包理解、重写、拆包、API 升级的 golden tasks 和指标 | C0-C6 | P2 | [x] 已完成 | 至少一套包级基准；记录 API 兼容率、测试通过率、token、时延和人工 review 时间 |
| C11 | 增量索引与缓存 | snapshot 增量重建、解析缓存、图谱缓存、上下文缓存、失效策略 | C1、C2 | P2 | [x] 已完成 | 包更新只重建受影响单元；缓存键包含 snapshot/version/hash；不返回过期证据 |

## 5. 关键接口草案

```text
code_intelligence.resolve(package, version) -> snapshot + package_profile
code_intelligence.graph(package, version, query) -> evidence nodes/edges
code_intelligence.context(package, version, symbols, budget) -> bounded context
code_intelligence.plan(package, version, task) -> RefactorPlan + evidence
code_intelligence.impact(package, version, change) -> callers/tests/docs/data impact
code_intelligence.diff(before_snapshot, after_snapshot) -> API/behavior/test diff
```

统一证据字段至少包含：

```text
evidence_id
snapshot_id
package / version / commit
unit_id / symbol
path / start_line / end_line
content_hash
tool_name
```

## 6. 生信领域规则 v0 方向

```text
Python / PyPI
  pyproject / lockfile / entry points / package data / pytest

R / Bioconductor
  DESCRIPTION / NAMESPACE / roxygen / S4 / testthat / vignette

Nextflow
  modules / subworkflows / channels / process / conda / container / nf-test

数据契约
  FASTQ / BAM / VCF / AnnData / h5ad / Seurat
  reference genome / annotation version / sample / batch / seed

可复现性
  dependency lock / container digest / runtime image / resource profile

合规
  package license / dependency license / SBOM / secret / vulnerability
```

## 7. 执行顺序

```text
Phase 0：事实层
  C0 PackageProfile
  C1 PackageGraph
  C2 Tool Gateway + Context Composer

Phase 1：修改与验证
  C3 RefactorPlan
  C4 Compatibility Gate
  C5 多语言 Sandbox

Phase 2：领域化与产品化
  C6 BioCodeRules
  C7 Code Workbench UI
  C8 Provider Port / Adapters
  C9 审计与治理扩展

Phase 3：规模化与评估
  C10 Benchmark / Evaluation
  C11 增量索引与缓存
```

## 8. 第一个可交付闭环

```text
C0 + C1 + C2
  -> 选定一个真实的 Python / R / Nextflow 包
  -> 生成 PackageProfile 和 PackageGraph
  -> 通过 Tool Gateway 查询 public API / callers / tests / impact
  -> 模型基于受限证据生成 RefactorPlan
  -> 不依赖任何特定模型
```

验收结果必须是：

```text
模型看到的不是整包源码，而是带版本的证据
每个结论都能回溯到 snapshot 和代码单元
没有工具证据时输出“证据不足”
```

## 9. 最终完成定义

```text
任意接入的模型都可以使用同一套代码事实和工具
包分析不需要整包硬吃
拆包/重写有结构化计划和影响面
修改经过兼容性、测试、sandbox 和人工审批
全过程可审计
provider 可以替换，工作台能力不被某个模型绑定
```

## 10. 完成记录（2026-12-21）

```text
C0-C11 已全部完成
Vue /bio/code 已包含 Package Workbench 面板
legacy frontend/package-workbench.html 保留为受治理例外
验证：2826 tests OK；web build OK；frontend boundary OK
```
