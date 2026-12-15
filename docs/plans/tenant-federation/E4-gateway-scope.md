# E4 计划表：Gateway Scope

> 阶段：E4  
> 状态：已完成  
> 依赖：E3  
> 解冻：2026-12-15 T-001 Phase 2

---

## 1. 目标

```text
scope = own | main | both
target = own | main
tenant:<other> 结构性拒绝
```

main 访问必须校验 E3 connector token，且 token tenant 必须与当前 tenant 一致。

---

## 2. 决策

| 编号 | 决策 | 结论 |
|---|---|---|
| D4-1 | scope | 只接受 own/main/both |
| D4-2 | target | 只接受 own/main；peer target 拒绝 |
| D4-3 | main 访问 | 校验 connector token |
| D4-4 | 数据路由 | gateway 只调用 reader port，不直接拿 DSN |

---

## 3. 任务表

| 子任务 | 内容 | 产物 | 验收 |
|---|---|---|---|
| E4.1 | scope 解析 | `services/federation/gateway.py` | own/main/both |
| E4.2 | target 拒绝 | 同上 | tenant:<other> 拒绝 |
| E4.3 | main token 绑定 | 同上 | tenant mismatch 拒绝 |
| E4.4 | reader port | 同上 | own/main reader 分派 |
| E4.5 | 单测 | `tests/test_federation_gateway.py` | 全部通过 |
| E4.6 | 文档 | 本文件 + JSON | 与实现一致 |

---

## 4. 不在 E4 范围

```text
E5 全量 peer deny 集成测试
E6 support break-glass
E7 ImportSession
E8 quota/delete/migration
C-001 CodeRAG
```

---

## 5. 验收结果

```text
5 tests passed
```

## 6. 验收

```text
1. tenant:<other> target 拒绝
2. main target 需要 scope main/both
3. own target 需要 scope own/both
4. main 访问必须带有效 connector token
5. token tenant 不匹配拒绝
6. reader port 不接收 DSN
7. 单测通过
```
