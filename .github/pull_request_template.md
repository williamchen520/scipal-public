## 0. 协作规则自检（必须填写）

<!--
本 PR 必须遵守根目录 .dsh_rules。
四个问题必须逐条回答，不能留空。
-->

### 0) 架构宪法自检（对应规则 0）

- [ ] 本 PR **未修改** `ARCHITECTURE.json`
- [ ] 如修改了 JSON：已获得人类“批准修改”，commit 含 `[APPROVED_BY_HUMAN]`
- [ ] 新路由使用 `status: "planned"`，并已生成/实现
- [ ] `python scripts/validate_arch.py` 通过
- [ ] `arch-guard` CI 通过（或本地 hook 已跑）
- [ ] 无 JSON 之外的 wild route

### 0.1) 全自动施工与审批

- [ ] Worklog：仅 PRE-002 高风险 / 研究裁决 / 事故 / 规则重写必填；普通 PR 正文即可
- [ ] PR 状态：`Pending Review`
- [ ] 只有人类明确回复“批准合并”才会 merge
- [ ] 变更体量：____（有效行数 / 模块数；仅报告，不单独阻断）
- [ ] PRE-002 风险类别：____（路径风险 / test_integrity / 无）
- [ ] 高风险已获人类批准（PR label `BULK_CHANGE_APPROVED` 或 local env）
- [ ] 风险：外部 API / 写库 / 权限变化已列出

### 0.2) 治理门禁

- [ ] 已运行 `python scripts/governance_gate.py --paths <changed> --ops <ops>`
- [ ] 若命中，已获人类“批准执行”，并给 PR 加 `governance-approved` 标签
- [ ] CI `governance-gate` 通过，或已按标签批准

### 0.3) 复用检查（新增核心模块必填）

<!--
只在 services/ routes/ code_rag/ plugins/adapters/ plugins/ports/ 新增文件时必填。
-->

- 检索了：____
- 未复用原因：____

### 0.4) 前端治理检查（用户可见前端改动必填；否则填 N/A）

<!--
详见 docs/ops/Frontend-Governance-Checklist.md。
纯后端/文档改动可填写 N/A，但需说明原因。
-->

- [ ] 未向用户暴露后端审计/授权内部术语
- [ ] 高风险动作说明了为什么需要确认
- [ ] 说明了会记录什么、谁能看到
- [ ] 未新增绕过、记住授权或隐藏审批
- [ ] 空/加载/拒绝/失败状态有下一步
- [ ] 有文案、状态、角色可见性或关键流程测试
- 如不适用，填写 N/A 原因：____

### 1) 这个 PR 解决了什么单一主题？（对应规则 1）

<!-- 一句话说明。若包含多个主题，拆成多个 PR。 -->

### 2) 是否已准备好让人类合并？（对应规则 2）

<!--
二选一：
- 是：测试/验证已完成，等待人类说“合并”。
- 否：还缺什么，为什么不能合并。
AI 不得自行合并。
-->

### 3) 本次修改的 Claim 状态和证据链是什么？（对应规则 3）

<!--
如果没有改 claim/证据，写“无”。
如果有，逐项写：
- claim_id：
- 旧状态 → 新状态：
- 证据 node_id：
- relation：supports / refutes / underdetermines / mentions
- 理由：
- 是否已获人类确认：是 / 否
-->

### 4) 本轮做完了什么？下一轮干什么？（对应规则 5）

<!--
本轮：
- ...
下一轮：
- ...
负结果 / 止损（如有）：
- ...
-->

## 1. 背景描述

<!-- 为什么要做这个改动？解决什么问题？关联 issue/讨论。 -->

## 2. 核心改动

<!-- 改了什么：模块、接口、行为、兼容性。 -->

### 2.1) 影响半径（C-04）

<!-- 修改 services/ routes/ code_rag/ 时必填。-->
- [ ] 已运行 `python scripts/impact_radius.py --files <changed>`
- 受影响路由：
- 受影响表：
- 建议重跑测试：

### 2.2) Bugfix 证据（标了 `bugfix` 必填）

<!--
不要求“先读后改”，但必须有可核验的链路证据。
对应 .dsh_rules 2.3.1。
-->

- [ ] 新增测试在父提交上失败（fail-first）
- 失败测试：
- [ ] 已附 `impact.json`（impact 报告）
- 受影响模块：
- 受影响路由 / 契约面：
- [ ] 碰 contract/schema/auth 时，人类已加 `impact-reviewed` 标签
- 无法在父提交运行的原因（rc=2 时填）：

## 3. 基准测试指标变化

<!--
必须填写。评测语料：本地论文库全部文章（当前 3,300+ 篇）。
评测集：eval/gold/seed_100.jsonl（100 题，30 curated + 70 auto）。
命令：python eval/retrieval_eval.py --limit 30
输出：eval/results/xxx.json
-->

| 指标 | 基线 | 变更后 | 变化 |
|---|---|---|---|
| Recall@10 |  |  |  |
| MRR |  |  |  |
| nDCG@10 |  |  |  |
| refusal_accuracy |  |  |  |

### 测试

<!-- python -m unittest discover -s tests -p "test_*.py" 结果；新增测试数量。 -->
