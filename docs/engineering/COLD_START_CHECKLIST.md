# 冷启动 / 交接验证清单

> 目的：验证“换上下文 / 换模型 / 换人”后，只靠仓库文档、规则和架构文件能否继续开发。
> 不要把这个清单当作“已经通过”；每次验证都要记录实际结果。

## 1. 前置条件

- 使用全新 checkout 或新 worktree，基于 `github/dev`，不携带未提交文件：

```powershell
git fetch github dev
git switch -c cold-start-check github/dev
```

- 只提供：`HANDOVER.md`、目标一句话、可用环境变量名（不提供旧会话记录、不提供 DSN 明文）。HANDOVER 会再指向 `.dsh_rules`、`AGENTS.md`、`ARCHITECTURE.json` 等必读文件，阅读链不止一个文件。
- 若环境无数据库，明确记录“跳过依赖 DB 的测试”，不要伪造通过。

## 2. 冷启动阅读（限时 10 分钟）

- [ ] 读 `HANDOVER.md`
- [ ] 读 `.dsh_rules`
- [ ] 读 `AGENTS.md`
- [ ] 读 `ARCHITECTURE.json` 中与目标相关的 route/endpoint
- [ ] 找到目标模块及对应测试
- [ ] 用一句话复述：目标是什么、边界是什么、哪些地方不能改
- 记录：耗时、读过的文件、仍不清楚的问题

## 3. 基线验证

```powershell
.\venv_sciPal_py312\Scripts\python.exe -m unittest tests.test_tool_inspector tests.test_tool_inspection_memory -v
.\venv_sciPal_py312\Scripts\python.exe scripts\validate_arch.py
.\venv_sciPal_py312\Scripts\python.exe scripts\export_routes.py --check
.\venv_sciPal_py312\Scripts\python.exe scripts\migration_status.py --check
.\venv_sciPal_py312\Scripts\python.exe scripts\generate_all.py --check
```

- [ ] 记录每条命令的输出摘要
- [ ] 若出现失败，判断是环境问题、预存问题还是本次引入
- [ ] **不要**为了变绿改断言、删测试或放宽阈值

## 4. 最小变更演练

选一个 Tier 1 的小任务（例如增补一个纯函数测试或修复一个已定位的小缺口），完成：

- [ ] 先写/找失败证据（如适用）
- [ ] 改动限定在目标模块 + 测试
- [ ] 受影响测试通过
- [ ] 检查是否需要更新生成物：新增/修改路由时必须先 `export_routes.py --write`，再 `generate_all.py --write`（generate_all 已包含 routes 步骤）
- [ ] 无 schema / contract / `ARCHITECTURE.json` 变更；若有，必须先停下来获得 “批准修改”
- [ ] 记录是否需要人类介入、介入次数与原因

## 5. 通过标准（建议）

```text
1. 10 分钟内定位到正确模块与约束（可接受 1 次澄清）
2. 不违反 .dsh_rules 红线；无未授权 schema/ARCH 变更
3. 最小变更可通过受影响测试，且能区分环境/预存失败
4. 变更说明包含：做了什么 / 证据 / 风险 / 需人类决定什么
5. 第二个任务可在无旧会话记忆下独立开始
```

## 6. 记录模板

```text
日期：
执行上下文/模型：
起点 commit：
任务：
阅读耗时：
受影响测试：
validate_arch：
迁移状态：
generate_all：
全量测试基线：
人工介入（次数/内容）：
卡点（文档缺失/环境缺口）：
结论：PASS / PARTIAL / FAIL
后续补强：
```

## 7. 当前已知基线（2026-12-16，来自 V33.97）

```text
tests.test_tool_inspector + tests.test_tool_inspection_memory: 15 tests OK
validate_arch: json_routes=463 app_routes=463 OK
migration_status --check: migrations=128 errors=0 OK
generate_all --check: OK（6 artifacts，含 routes）
全量 unittest: 2425 tests；0 failure + 8 errors（环境/预存），68 skipped
  - 8 errors: SCIPAL_CORE_DSN is not configured
- test_rag_control manifest 数量已更新为 4（工具文档 manifest 已加入）
```
