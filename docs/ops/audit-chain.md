# 审计链校验

统一审计表 `public.audit_events` 采用 append-only + HMAC 链。

## 约束

- 数据库触发器拒绝 `UPDATE` / `DELETE`。
- 应用账号对表无 `UPDATE`、`DELETE` 权限。
- 每条事件写入 `prev_hash` / `event_hash`。
- `event_hash = HMAC-SHA256(key, prev_hash + canonical_event)`。
- 历史迁移前的旧行 `event_hash=''`，校验时标记为 `skipped_legacy`。

## 密钥

```bash
SCIPAL_AUDIT_HMAC_KEY=<32+ bytes random secret>
```

生产必须设置。未设置时使用开发默认值，**不能用于生产**。

## 校验

```bash
python scripts/verify_audit_chain.py
python scripts/verify_audit_chain.py --workspace ws_default
```

退出码 1 表示链断裂。建议每日跑一次，并把失败接入告警。

## 边界

HMAC 密钥能防“改库后重算”，不能防持有密钥的人伪造整条链；密钥必须与数据库权限分离。
