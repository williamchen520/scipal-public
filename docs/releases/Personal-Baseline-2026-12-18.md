# Personal Edition Baseline（2026-12-18）

```text
tag: personal-baseline-2026-12-18
commit: 7fcb834edd0369c2c88b46eb7312850c62873b8d
base: dev
```

## 范围

```text
P0.1–P0.23 全部完成
P1.1 Personal self-approval
P1.2 DSH plugin loop
P1.3 PostgreSQL backup/restore
P2.1 code index freshness
P2.2 Personal Owner / Maintainer UI
P2.3 Personal Runbook
```

## 关键约束

```text
Personal 运行时只使用 PostgreSQL；SQLite 不属于 Personal 备份范围
所有模型调用经 ModelGateway
插件 manifest 独立声明 model_binding
Personal Owner / Maintainer 可以 self-approval，但必须显式标记，Agent 不可自批
报告/证据/审批/备份均可追溯
DSH 关闭时运行时仍可工作
```

## 复现

```bash
git fetch --tags
git checkout personal-baseline-2026-12-18
python scripts/bootstrap_personal.py --doctor
python scripts/bootstrap_personal.py --smoke
python scripts/public_demo.py
python scripts/check_plugins.py
python scripts/code_freshness.py --max-age-days 30
```

完整操作见 [Personal Runbook](../ops/Personal-Runbook.md)。

## Fork / 迁移

```text
从该 tag 建立 Enterprise 仓库时，只迁移 tracked 代码；
不复制 .env、data、logs、backups 或本机绝对路径；
Enterprise 专属能力在 fork 后单独演进。
```
