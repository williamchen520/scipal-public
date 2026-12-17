# Personal Self-Approval（P1.1）

Personal 模式允许单个 human owner 自批本地研究动作，但必须显式标记，不能伪装成 maker-checker。

## 当前 allowlist

```text
agent_task.approve
```

其他动作继续走各自 `require_human_action()` / decision 路径；未进入
`SELF_APPROVABLE_ACTIONS` 的动作不能使用 self-approval 标记。

## 标记

`agent_task_decisions.personal_self_approval`（P0.19）持久化布尔标记。

审计事件通过 `self_approval_event(...)` 生成，metadata 包含：

```text
personal_self_approval = true
self_approval_scope = personal_owner
self_approval_action
self_approval_actor
decision_id
```

## Agent 禁止自批

```text
actor=agent / assistant / plugin / system / runtime / worker / dsh
actor 以 agent: / plugin: / system: 开头
  -> 拒绝
```

服务层 `validate_personal_self_approval` 与 `self_approval_event` 都会拒绝；
HTTP 路由仍由 `require_human_action()` 保护。
