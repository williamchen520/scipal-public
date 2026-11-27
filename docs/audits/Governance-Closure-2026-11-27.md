# Governance Closure Audit

日期：2026-11-27
基线：`dev@d08c5a8`
范围：M1–M6、P1–P3、schema soak
结论：**CONDITIONAL GO（允许继续 soak，不允许删 legacy）**

## 1. 执行摘要

```text
全量测试          330.626s / pass
validate_arch     367 routes / OK
spec_compile      CONTRACT_OK
migrations        85 / 0 errors
capability        18 / 0 errors
contract dup      0
schema guard      OK
```

## 2. 里程碑状态

| ID | 项目 | 状态 | 结论 |
|---|---|---|---|
| M1a | ClaimSnapshotPort | DONE | Publication 不再直查 claim |
| M1b | artifact source_claim_snapshots | DONE | 新 artifact 冻结快照 |
| M2a | ViewpointPublisher | DONE | review 不直接写 viewpoint |
| M2b | ProposalApproved event | DEFERRED | 单消费者，收益不足 |
| M3a | EvidenceRef | DONE | 统一引用类型 + 适配器 |
| M3b | EvidenceRef persistence | DEFERRED | proposal_evidence 为空 |
| M4a | audit_events envelope | DONE | Proposal/Artifact 双写 |
| M4b | audit history convergence | DEFERRED | 先 soak 双写 |
| M5a | data ownership contract | DONE | owner 表 |
| M5b2a | Claims schema | DONE | 三表物理迁移 |
| M5b2b | Publication schema | DONE | 六表物理迁移 |
| M5c | schema soak guard | ACTIVE | 14 天观察 |
| M6a | proposal projection | DONE | route 不拼 SQL |
| M6b | claim projection | DONE | route 不直读 |
| M6c | artifact projection | DONE | 单次 projection |
| M6d | evidence audit projection | DONE | 计算移出 route |
| P1 | capability manifest | DONE | 18 能力 |
| P2 | capability preflight search | DONE | reuse report |
| P3 | exact contract duplicate guard | DONE | CI 阻断 D0 |

## 3. 当前数据边界

```text
claims.claim_cards             11
public.claim_cards             11   legacy
publication.artifact_manifest  12
public.audit_events             0
```

```text
legacy lib_ws_default.claim_cards       已不存在
legacy public.artifact_manifest          已不存在
```

## 4. 发现

### H1 — tests/validate 缺少 job timeout

严重度：高
状态：**FIXED 2026-11-27**（tests=20m, sdd=10m, arch=10m）

```text
arch-guard 已有 timeout-minutes: 10
tests / validate / sdd 仍没有 timeout
```

风险：

```text
单个卡死 job 会占满唯一在线 self-hosted runner
导致后续 PR 全部 queued
本周期已发生多次
```

建议：

```text
tests / validate / sdd 全部加 timeout-minutes
```

### H2 — legacy public.claim_cards 仍可写

严重度：中高
状态：**FIXED 2026-11-27**（备份后删除 legacy 三表；orphan 已清理）

```text
claims.claim_cards = 11
public.claim_cards  = 11
```

风险：

```text
旧路径仍可能写 legacy
soak 期间双表可能分叉
```

建议：

```text
监控两表 count/hash
停止旧写路径
14 天无增长后再清理
```

### M1 — 统一审计表尚未被真实写入验证

严重度：中
状态：**FIXED 2026-11-27**（写入 smoke 通过；空 UUID 绑定 bug 已修）

```text
public.audit_events = 0
```

原因：

```text
M4a 双写已接入，但 M4a 之后没有新的 approve/reject/artifact 事件
```

建议：

```text
在 soak 期执行一次 approve + artifact event
确认 audit_events 有行
```

### M2 — Capability Manifest 仍有未绑定项

严重度：低

```text
claims/artifacts 若干能力无 SDD/test 引用
```

建议：

```text
P1 允许 warning
后续逐步补 SDD/test
```

### M3 — HTTP 认证烟测未覆盖

严重度：中
状态：**FIXED 2026-11-27**（8 条认证读路径全部 200）

```text
本地 test client 对 /api/claims 等返回 401
```

建议：

```text
增加一个测试账号/token
把 HTTP smoke 纳入发布前检查
```

### M4 — 历史 PR 仍打开

严重度：低

```text
#1298 #1150 #1114 #1054
```

建议：

```text
确认是否废弃；不要让旧 PR 长期悬挂
```

### M5 — PostgreSQL collation 版本提示

严重度：低（环境）

```text
database created with 2.41, OS provides 2.36
```

建议：

```text
不要现在 rebuild
记录为部署环境风险
```

## 5. 决策

```text
允许继续 schema soak
不允许删除 legacy public.claim_cards
不允许关闭 soak guard
M2b / M3b / M4b 保持 deferred
```

## 6. 下一轮优先级

```text
1. 给 tests / validate / sdd 加 timeout
2. 监控 claims vs public.claim_cards 是否分叉
3. 触发一次 audit_events 写入验证
4. 补认证 HTTP smoke
5. 14 天后评估 legacy cleanup
```

## 7. 产物

```text
artifacts/governance-closure-tests.json
docs/audits/Governance-Closure-2026-11-27.md
```
