# E3 计划表：Tenant Connector

> 阶段：E3  
> 状态：已完成  
> 依赖：E2  
> 解冻：2026-12-15，人工决策 T-001 Phase 2 解冻

---

## 1. 目标

```text
tenant -> main
短时 token
不共享 DSN
不共享数据库账号
```

connector 只允许访问 main hub，不允许 tenant -> tenant。

---

## 2. 决策

| 编号 | 决策 | 结论 |
|---|---|---|
| D3-1 | 拓扑 | 仅 tenant -> main |
| D3-2 | 认证 | 短时签名 token，TTL <= 300s |
| D3-3 | 传输 | HTTP gateway base URL，不使用共享 DSN |
| D3-4 | 账号 | token 绑定 tenant/library，不共享 DB 账号 |
| D3-5 | 范围 | 只申请 main scope；拒绝 peer tenant scope |

---

## 3. 任务表

| 子任务 | 内容 | 产物 | 验收 |
|---|---|---|---|
| E3.1 | 短时 token 签发 | `services/federation/connector.py` | TTL / audience / scope |
| E3.2 | token 校验 | 同上 | 签名、过期、篡改拒绝 |
| E3.3 | connector HTTP client | 同上 | Bearer + gateway URL，无 DSN |
| E3.4 | 单测 | `tests/test_tenant_connector.py` | 全部通过 |
| E3.5 | 文档 | 本文件 + JSON | 与实现一致 |

---

## 4. 约束

```text
secret 只从环境读取，不写进 token
token 不包含 DSN、密码、数据库账号
tenant_id / library_id 必须属于当前 principal
只允许 main scope
```

---

## 5. 不在 E3 范围

```text
E4 gateway 路由实现
E5 peer deny 集成测试
E6 support break-glass
E7 ImportSession
E8 quota / delete / migration
C-001 CodeRAG 多租户
```

C-001 需要单独复评，不因 T-001 解冻自动解冻。

---

## 6. 验收结果

```text
7 tests passed
```

## 7. 验收

```text
1. 无 tenant 权限拒绝签发
2. TTL > 300s 拒绝
3. tenant:other scope 拒绝
4. 过期 / 篡改 / 错误 audience 拒绝
5. token 不含 DSN / 数据库账号
6. HTTP client 使用 Bearer token
7. 单测通过
```
