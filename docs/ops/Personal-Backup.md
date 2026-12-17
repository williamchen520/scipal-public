# Personal Backup / Restore（P1.3）

Personal 运行时只使用 **PostgreSQL**。本流程不生成 SQLite 快照。

## 备份

```bash
export SCIPAL_CORE_DSN=...
export SCIPAL_BACKUP_PASSPHRASE=...
python scripts/personal_backup.py \
  --dsn-env SCIPAL_CORE_DSN --dest-dir backups --label core
```

生成：

```text
core-<stamp>.dump.enc         pg_dump custom format + openssl 加密
core-<stamp>_config.zip       配置备份（不含真实 .env 密钥）
core-<stamp>_manifest.json
  database_label / dsn_env
  backup_sha256 / config_sha256
  config_files
  table_digests (public.audit_events / public.rag_evidence / public.evidence_rows)
```

流程：

```text
pg_dump --format=custom --no-owner --no-acl
  -> pg_restore --list（验证可读）
  -> openssl enc aes-256-cbc（需要 SCIPAL_BACKUP_PASSPHRASE）
```

manifest 不保存 DSN 或 passphrase。

## 恢复

恢复到显式指定的 PostgreSQL 目标：

```bash
export SCIPAL_RESTORE_DSN=...
python scripts/personal_backup.py \
  --manifest backups/core-<stamp>_manifest.json \
  --target-dsn-env SCIPAL_RESTORE_DSN \
  --restore-config-dir data/restored-config \
  --force
```

流程：

```text
校验 backup/config sha256
openssl 解密到临时文件
pg_restore --clean --if-exists --no-owner --no-acl
恢复配置 zip
比对 audit_events / rag_evidence / evidence_rows 摘要
```

`--force` 必须显式提供；恢复是破坏性操作。恢复后 `verify.ok` 必须为 true。

## 与部署脚本关系

```text
deploy/pg_backup.sh   持续定时备份 core / corpus / artifacts
scripts/personal_backup.py  一次性备份 + 可验证恢复演练 + 配置备份
```

SQLite 仅作为仓库历史/legacy 代码存在，不属于 Personal P1.3 备份范围。
