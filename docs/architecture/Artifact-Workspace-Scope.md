# Artifact Workspace/Tenant Scope (B5)

> 状态：active（2026-12-15）

## 1. 目标

```text
artifact payload 有 workspace_id
新 object key 使用 tenant/workspace 前缀
旧 key / 旧 bytea 继续可读
```

## 2. object key

```text
有 workspace：
  tenants/<workspace_id>/artifacts/<artifact_id>/<sha256>

无 workspace（旧调用）：
  artifacts/<artifact_id>/<sha256>
```

## 3. 数据库

`artifact_payloads` 增加：

```text
workspace_id text not null default ''
```

迁移：

```text
deploy/artifacts/003_artifact_workspace_scope.sql
```

## 4. 边界

```text
当前对 manifest 的 workspace/owner 检查仍在 routes/artifacts.py
payload row 的 workspace_id 用于对象命名和审计
后续跨租户 payload 访问仍应由 manifest ACL + 服务层校验
```
