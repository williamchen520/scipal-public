# 治理拦截门禁计划表

日期：2026-11-27
基线：`dev@255e404`
关联：生信 Agent 接入方案 v0.1 / 建议稿 §18
原则：门禁必须确定性、可解释、低误报；不与 manifest 校验器合并。

## 1. 现状盘点

| # | 信号 | 现状 | 处置 |
|---|---|---|---|
| 1 | 变更体量与风险分级 | 已有 `precheck_change_size.py` v2；P1-P4 已实现 | 体量只报告；路径/测试完整性风险需人工批准 |
| 2 | 覆盖 stock module | 已有 `precheck_stock_module.py` | 保留 |
| 3 | 新模块无任何 import | **缺失** | 本轮补 |
| 4 | 新函数名与现有函数相似 | **缺失** | 本轮补 |
| 5 | 单次变更跨 ≥2 模块目录 | **缺失** | 本轮补 |
| 6 | AST 代码块相似 >0.7 | 缺失 | 后续可选 |
| 7 | 新建前“先找再写”声明 | **已补** `reuse_gate.py` | 保留 |
| 8 | destructive 操作 checkpoint/undo | 部分人工 | 后续流程门禁 |
| 9 | 运行时 manifest ↔ 治理 capability 绑定 | **已补** `capability_binding_guard.py` | 保留 |

## 2. 本轮实施（P0）

> 状态：G1/G2/G3、复用声明、binding 已实现；destructive checkpoint 与 AST 相似度仍在后续。

### G1 新模块无 import

```text
对象：services/ routes/ code_rag/ 下新增 .py
排除：__init__.py / tests / scripts / migrations
判据：全仓 AST import 扫描后无任何入向引用
级别：BLOCK
理由：新模块没人引用，要么死代码，要么平行实现
```

### G2 新函数名相似

```text
对象：新增 .py 中的顶层函数/方法
判据：与现有函数名归一化后 similarity >= 0.80
级别：WARN
理由：改名重写是局部优化陷阱的典型形态
```

### G3 跨模块半径

```text
对象：本次 diff 的代码文件
判据：跨 >=2 个模块目录
级别：WARN
理由：回滚半径比行数更接近真实风险
```

## 3. 后续（P1）

| 门禁 | 目的 | 触发 |
|---|---|---|
| 先找再写声明 | 新建模块前必须写复用检查 | PR body / commit trailer |
| manifest 绑定 | `capability_id` ↔ `plugin_id` | 生信 Phase 0 |
| destructive checkpoint | 删表/覆盖交付物前备份 | 人工 + 脚本 |
| AST 相似度 | 抓复制粘贴 | 可选，高成本 |

## 4. CI 接入

```text
pr.yml tests job
  -> drift_guard.py --base origin/<base> --strict
```

行为：

```text
G1 命中     -> exit 1
G2/G3 命中  -> exit 0 + WARN
无代码变更  -> OK
```

## 5. 验收

```text
新增 services 模块无 import -> BLOCK
新增函数名近似现有函数     -> WARN
一次改动跨两个模块目录     -> WARN
scripts/tests 新文件       -> 不误报
```

## 6. 与生信方案的关系

```text
Phase 0 决策：已完成
Phase 1 Evidence union
  -> 先由 G1/G2/G3 保护，不允许新增平行 evidence 实现
Phase 2 bio_runner
  -> 需要 P1 manifest 绑定门禁
```

本表只列门禁，不涉及生信业务实现。
