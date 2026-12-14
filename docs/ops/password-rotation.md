# 管理员口令轮换

`scripts/rotate_admin_password.py` 用于轮换单个租户用户的口令。

## 安全约束

- 脚本**不会**把口令打印到 stdout。
- 口令来源优先级：`--password-file` → stdin 管道 → 自动生成。
- 自动生成时，口令写入仅当前用户可读的临时文件，stdout 只打印文件路径。
- 不要在 CI、日志采集、录屏或共享终端里使用自动生成模式。
- 拿到口令后应立即存入部署密钥管理器，并删除临时文件。

## 用法

```bash
# 从文件读取（推荐）
python scripts/rotate_admin_password.py --username ui_admin --password-file /secure/path

# 从 stdin 读取
printf '%s\n' "$NEW_PASSWORD" | python scripts/rotate_admin_password.py --username ui_admin

# 自动生成：stdout 只有路径
python scripts/rotate_admin_password.py --username ui_admin --quiet
```

Windows 上 `os.chmod(0o600)` 不能完全表达 POSIX 权限，临时文件应放在仅当前用户可访问的目录，并在使用后删除。
