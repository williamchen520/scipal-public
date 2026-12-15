# E5 计划表：Tenant Peer Deny Tests

> 阶段：E5  
> 状态：已完成  
> 依赖：E4  
> 解冻：2026-12-15 T-001 Phase 2

---

## 1. 目标

```text
tenantA -> tenantB 结构性拒绝
tenantB -> tenantC 结构性拒绝
不是 UI 隐藏，不是前端过滤
```

---

## 2. 拒绝面

```text
catalog target
gateway target
gateway token tenant mismatch
connector token for non-member tenant
```

---

## 3. 任务表

| 子任务 | 内容 | 产物 | 验收 |
|---|---|---|---|
| E5.1 | peer target 测试 | `tests/test_tenant_peer_deny.py` | tenantA→B 拒绝 |
| E5.2 | peer tenant token 测试 | 同上 | token tenant 不匹配拒绝 |
| E5.3 | non-member tenant 测试 | 同上 | catalog/connector 拒绝 |
| E5.4 | reader 不被调用 | 同上 | peer 请求不触发 reader |
| E5.5 | 文档 | 本文件 + JSON | 与实现一致 |

---

## 4. 不在 E5 范围

```text
E6 support access + audit
E7 ImportSession
E8 quota / delete / migration
C-001 CodeRAG
```

---

## 5. 验收结果

```text
6 tests passed
```

## 6. 验收

```text
1. tenantA -> tenantB gateway target 拒绝
2. tenantA -> tenantC gateway target 拒绝
3. catalog peer target 拒绝
4. token tenant mismatch 拒绝
5. 非成员 tenant 无法拿 link / token
6. peer 请求不调用 reader
7. 单测通过
```
