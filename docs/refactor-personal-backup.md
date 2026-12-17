# refactor-personal-backup

[OVERWRITE_ALLOW]

PR #1762 的首版实现按现有 `backup_sqlite.py` 做了 SQLite 兼容库快照。
用户已明确澄清：Personal 运行时只使用 PostgreSQL，不使用 SQLite。

因此本次整体替换 `scripts/personal_backup.py`：

```text
删除 SQLite 备份逻辑
改为 pg_dump / pg_restore / openssl 备份恢复
保留 config archive、sha256、audit/evidence 摘要校验
移除 scripts/sqlite_script_allowlist.txt 中的该脚本
```

相关测试同步改为 PostgreSQL-only，不再引用 sqlite3。
