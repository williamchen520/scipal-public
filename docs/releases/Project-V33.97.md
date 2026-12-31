# SciPal V33.97 — Research Preview

> 发布说明。日期：2026-12-29。
> 基线：v33.96-research-preview（de511e2）。版本轨说明见 [VERSION-MAP](VERSION-MAP.md)。

## Identifiers

```text
VERSION:       V33.97
Tag:           v33.97-research-preview（2026-12-29 创建并推送 GitHub / Gitee；保留为原发布 tag）
Concept DOI:   10.5281/zenodo.24753778
V33.97 归档 DOI: 10.5281/zenodo.25833916（2026-12-31）
旧归档 DOI:    10.5281/zenodo.25687510（v0.1.5-preview，2026-12-27；不覆写）
Source commit: 88d7ff1f1babad5d8c97def5a3500fb7a83c164c
```

## 主题

V33.97 把可审计科研工作流继续推进到可执行代码与真实科学依赖：
H5 code materialization 主链路、PRE-002 v2 变更风险门禁、Harness 质量与
goldens 覆盖、以及发布/门禁可验证性一起收口。

## 主要变化

### 1. H5 code materialization 主链路

```text
H5.1  snapshot + hash-verified full file
H5.2  edit context builder
H5.3  PatchProposal（已有文件只允许 unified diff）
H5.4  CodeMaterializer + RunnableScriptBundle（未修改文件字节不变）
H5.5  受控 Docker sandbox：依赖 probe / entrypoint / tests / artifacts / 失败码
H5.6  Harness materialization assertions、replay/compare
H5.7  packaging 26.3 局部修改 goldens
主链路 CodeWorkspace / CodeDerivation -> materialization -> sandbox -> Harness
```

不自动 apply / freeze / ToolRelease；保留人类审批点与 persisted provenance。

### 2. PRE-002 v2 与门禁

```text
change-size 预检：fixture/vendor snapshot 独立计量
risk classes：EXECUTION_BOUNDARY / DEPLOY_DEPENDENCY / GATE_SELF
test integrity report
受保护门禁文件的 human exception credential 流程
本地门禁状态发布到 GitHub PR
```

### 3. 真实生物信息学 goldens 与调度

```text
scanpy 1.12.5 / dplyr 1.1.4 / limma 4.1.5 / anndata 0.13.5
nf-core/scrnaseq 4.2.0 nf-test golden
Docker goldens 调度：packaging / scanpy / anndata / r / r_bioc / nextflow
```

### 4. Harness 与发布工程

```text
Harness H1-H3：控制面分页/查询收敛、DSN 与可选 MCP mount、
              live model quality regression、runner latency 与 adapter metrics
release preflight + Release Checklist
CI attestation 与 audit-chain anchor 导出
版本轨与发布拓扑文档收敛（VERSION-MAP）
仓库运行期产物治理（artifacts / desktop build / parsed XML cache 清理口径）
```

## 验证

```text
local CI:                 3166 tests OK（commit f82d54f6）
local merge gate:         LOCAL_MERGE_GATE_OK commit=f82d54f6 tests=3166
release preflight:        RELEASE_PREFLIGHT_OK（local gate + web tests + web build + snapshot dry-run）
source snapshot dry-run:  files 3186, problems []
release snapshot:         dist/scipal-V33.97-source.zip
                          sha256 0eca0bcaca961468e2f29e1ea1be219617f8bcd5c7adc2e725c00a2cd182d815
                          bytes 13199421, test record 3166 tests pass
```

## Snapshot

只包含 git-tracked 文件，排除私有论文、语料数据、documents、indexes、logs、
reports、plans、validation notes、audits。

```text
files:   3186
sha256:  0eca0bcaca961468e2f29e1ea1be219617f8bcd5c7adc2e725c00a2cd182d815
manifest: dist/scipal-V33.97-manifest.json
```

## Known limitations

```text
research preview，不是生产服务；不用于临床或受监管决策
V33.97 已归档为 10.5281/zenodo.25833916；旧 v0.1.5-preview 记录保持不变
TES/HPC 真实硬件验证仍暂停（仅 pre-research）
legacy-size-gate 退场计划在本 release 之后单独执行
DSH 是可选外部 agent runtime；Harness 控制面属于 SciPal
```
