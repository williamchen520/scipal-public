# SDD 文档入口

> 不要从头读。按你的目的选一条。

## 我只是想了解这是什么

[QUICKSTART.md](QUICKSTART.md) — 一页，约 3 分钟。

先看这一句：

```text
不是让 AI 自动写更多代码，
而是让 AI 改完后，能证明它没有绕过人类批准的规则。
```

## 我要改代码

[CHECKLIST.md](CHECKLIST.md) — 动手前/改完/合并前各看一遍。

## 我要改高风险项（数据/schema/权限/租户/向量）

[CHANGE-RISK-PLAN.md](CHANGE-RISK-PLAN.md) — 风险分级与推进计划。

[CHANGE-RISK-TEMPLATE.json](CHANGE-RISK-TEMPLATE.json) — 每次高风险变更的声明模板。

## 我是 AI / 维护者，需要完整规则与实现

[SDD-DEVELOPMENT.md](SDD-DEVELOPMENT.md) — 完整参考：规则、文档、命令、CI、同步矩阵、人工门禁。

## 我要升级 DSH / 外部编排器

[DSH-version-lock.md](../ops/DSH-version-lock.md) — 版本锁定、升级 gate、回滚。

[SDD-DEVELOPMENT.md](SDD-DEVELOPMENT.md) §12 — SDD 对外部依赖升级的规则。

## 我只看具体证据

- [ACCEPTANCE-MATRIX.md](ACCEPTANCE-MATRIX.md) — spec rule -> acceptance -> test/CI
- [GOVERNANCE-EXCEPTIONS.md](GOVERNANCE-EXCEPTIONS.md) — 无法追溯修复的流程例外
- `../.dsh_rules` — 最高优先级协作规则
- `../../docs/architecture/generated/` — 生成的地图与路由

- [BACKLOG.md](BACKLOG.md) — 未完成项、验收与触发条件
