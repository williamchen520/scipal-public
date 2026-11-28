# SciPal Readiness Plan (2026-11-26)

> 状态：R1 IN PROGRESS；先修对外发布边界，再做 DOI 自动化与覆盖。

## 目标

把已经跑通的主链从“可演示”提升到“可重复、可审计、不可误发布”。

## 里程碑

| ID | 里程碑 | 状态 | 验收 |
|---|---|---|---|
| R1 | Release-gated external renditions | DONE | PDF/MD/DOCX/KB 必须 release approval |
| R2 | DOI automation | DONE | Zenodo dry-run + publish gate + mock tests |
| R3 | DOI in KB/citation | DONE | KB/citation 暴露 DOI |
| R4 | DOI versioning | DONE | claim 修订 -> new artifact -> Zenodo new version |
| R5 | Batch claim evidence coverage | DONE | 真实 claim anchor/snapshot 批量治理 |
| R6 | CI enforcement | BLOCKED (fallback done) | private dev required check 或等效门禁 |

## R1 Release-gated external renditions

| ID | 任务 | 状态 | 验收 |
|---|---|---|---|
| R1.1 | `/pdf` 要求 release approval | DONE | 未 release -> 409 |
| R1.2 | `/markdown` `/docx` `/kb` 同样要求 | DONE | 未 release -> 409 |
| R1.3 | 文档与测试 | DONE | 正/负路径均有验证 |

退出条件：

```text
publication gate PASS + release_approved -> 200
publication gate PASS + no release        -> 409
publication gate BLOCKED                  -> 409
```

## R2 DOI automation

| ID | 任务 | 状态 | 验收 |
|---|---|---|---|
| R2.1 | Zenodo deposit script | PENDING | token 从文件/env 读，不落库 |
| R2.2 | dry-run + reserve + publish gate | PENDING | publish 必须显式确认 |
| R2.3 | mock API tests | PENDING | 不联网可测创建/上传/publish |

## R3 DOI in KB/citation

| ID | 任务 | 状态 | 验收 |
|---|---|---|---|
| R3.1 | artifact.json 增加 DOI | PENDING | KB 可读 |
| R3.2 | citation 包含 DOI | PENDING | release/PDF 一致 |

## R4 DOI versioning

| ID | 任务 | 状态 | 验收 |
|---|---|---|---|
| R4.1 | concept DOI + version DOI 规则 | PENDING | 修订不覆盖已发布记录 |
| R4.2 | new version 流程 | PENDING | 人工确认后发布新版本 |

## R5 Batch claim evidence coverage

| ID | 任务 | 状态 | 验收 |
|---|---|---|---|
| R5.1 | missing_anchor 队列 | PENDING | 每个真实 claim 有明确状态 |
| R5.2 | 批量 snapshot + audit | PENDING | 不允许静默 NULL |

## R6 CI enforcement

| ID | 任务 | 状态 | 验收 |
|---|---|---|---|
| R6.1 | private required check | PENDING | sdd-pipeline-falsify 失败不可 merge |
| R6.2 | 或 merge bot 门禁 | PENDING | 无 GitHub Pro 时的等效方案 |

## 明确不做

```text
不恢复 scipal-public 自动同步
不自动 promote/accept claim
不自动 publish DOI
不以 CI 绿替代真实 claim 验收
```
