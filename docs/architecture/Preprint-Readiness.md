# 预印本就绪清单

> 日期：2026-11-18  
> 状态：系统稳定化阶段  
> 目的：区分“功能完成”和“论文可复现”

---

## 1. 当前硬指标

```text
tests          1478 OK (22 skipped)
local_gate     OK
migrations     61 / 0 errors
routes         316 / 316
audit store    PostgreSQL
outbox         atomic + worker
```

这些是工程状态，不是论文结论。

---

## 2. 系统就绪闸门

### G1 可复现

```text
[ ] Docker compose 一键启动
[ ] 固定依赖版本
[ ] 固定模型/索引快照
[ ] 示例数据可下载
[ ] 审计账本样例
```

### G2 可验证

```text
[x] 全量测试
[x] migration lock
[x] 审计链校验
[x] 关闭闸门（服务端验证）
[ ] 外部机器复现一次
```

### G3 可审计

```text
[x] evidence ledger
[x] claim -> evidence
[x] error lifecycle
[x] action/revision 链
[x] outbox + worker
[ ] 真实科研人员使用记录
```

### G4 可引用

```text
[ ] LICENSE
[ ] CITATION.cff
[ ] 数据/模型许可证
[ ] 版本号 / release tag
[ ] DOI（Zenodo）
```

未满足 G1–G4：

```text
不投预印本
```

---

## 3. 三篇论文状态

### P2 文献 RAG / audit（优先）

```text
RQ / 负结果 / 审计闭环   完成
E1 recall vs audit        完成（词项 facet）
E2 anchor 标注            已放弃
正文 draft                papers/P2-audit-first/main.md
真实使用数据              缺
```

需要：

```text
[ ] 20–50 条真实使用 ledger
[ ] audit yield / closure 的真实分布
[ ] 人工复核样本
```

### P1 平台 / MCP / SDK

```text
双层 MCP 图 / 插件隔离   完成
外部插件模板             完成
外部用户                 缺
```

需要：

```text
[ ] 1–3 个外部开发者试用
[ ] 集成成本记录
[ ] 故障隔离案例
```

### P3 CodeRAG

```text
benchmark 设计           完成
最小 fixture             完成
真实任务集               缺
```

需要：

```text
[ ] 10–20 个任务
[ ] test pass / apply / failure taxonomy
[ ] 与无检索基线对照
```

---

## 4. 手稿润色 skill（后置）

现有：

```text
skills/manuscript-polish/SKILL.md
```

定位正确：

```text
只改语言
不改 claim
不改 citation
不改数字
不加强因果
```

### 与审计系统的边界

```text
润色本身不进 evidence ledger
事实核查才进 ledger
润色不得改变 claim 的 evidence 关系
```

### 需要补的验证

```text
[ ] 禁止改动 citation 的测试
[ ] 禁止改动数字/单位的测试
[ ] 禁止加强因果的测试
[ ] 对 unsupported claim 只标不改
[ ] 输出 diff + edit log
```

### 不做

```text
不让润色 skill 自动改稿并提交
不让它生成新引用
不让它把格式修改写进账本
```

---

## 5. 顺序

```text
1. 系统稳定化（G1–G4）
2. P2 真实使用数据
3. P1 外部试用
4. P3 任务集
5. 手稿润色 skill 验证
6. 预印本
```

不是：

```text
先写论文再补证据
```

---

## 6. 一句话

```text
功能闭环已经成立
论文就绪还差“可复现发布 + 真实使用数据 + 外部复现”
```
