# Personal Runbook（P2.3）

适用对象：单机 Personal Owner / Maintainer。数据库只使用 PostgreSQL；SQLite 不属于 Personal 运行范围。

## 1. 启动

```bash
cd D:\sciPal
python scripts/config_template.py --check
python scripts/bootstrap_personal.py --init
# 编辑 .env：SCIPAL_CORE_DSN / SCIPAL_LLM_* / SCIPAL_BACKUP_PASSPHRASE
python scripts/bootstrap_personal.py --doctor
python scripts/migration_status.py --check
python api_server_factory.py
```

检查：

```bash
curl -fsS http://127.0.0.1:5000/api/health
python scripts/bootstrap_personal.py --smoke
python scripts/public_demo.py
```

## 2. 升级

```text
1. 记录当前 SHA，先备份
2. 获取新代码，运行测试/守卫
3. 应用 PostgreSQL migrations
4. 重启服务并做健康检查
5. 保留旧 SHA 与旧备份用于回退
```

```bash
git rev-parse HEAD > artifacts/deployed-sha.txt
python scripts/personal_backup.py --dsn-env SCIPAL_CORE_DSN --dest-dir backups
git fetch github dev
git checkout <new-sha>
python -m unittest discover -s tests -p "test_*.py"
python scripts/migration_status.py --check
python scripts/validate_arch.py
python scripts/spec_compile.py --check
```

## 3. 回退

应用回退：

```text
停止服务 -> 在单独 worktree 检出 last-known-good SHA -> 按该 SHA 启动
```

数据库回退：

```bash
python scripts/personal_backup.py \
  --manifest backups/core-<stamp>_manifest.json \
  --target-dsn-env SCIPAL_RESTORE_DSN \
  --restore-config-dir data/restored-config \
  --force
```

约束：

```text
不要用旧应用直接对接更新过的 schema；
恢复前确认 migration compatibility；
恢复后必须 verify.ok=true，audit/evidence 摘要不变。
```

## 4. 模型与插件配置

模型：

```text
SCIPAL_LLM_PROVIDER=ollama|openai
SCIPAL_LLM_MODEL / SCIPAL_LLM_LIGHT_MODEL
SCIPAL_MODEL_GATEWAY_LOCAL_ONLY=1         默认 local-only
SCIPAL_MODEL_DATA_CLASS=internal|public
SCIPAL_PSEUDONYM_KEY=...                 模型输入自动 pseudonymization 的 key
SCIPAL_PSEUDONYM_STUDY_ID=...            默认 study；未设置时用 default
SCIPAL_PSEUDONYM_TEXT_PATTERN=...        额外自由文本标识 regex
SCIPAL_PSEUDONYM_KNOWN_IDS=["CHIP001"]    精确 known-ID JSON 数组
SCIPAL_SEQUENCE_QC_ROOT=...              sequence_qc 允许读取的目录（默认 cwd）
SCIPAL_BED_STATS_ROOT=...                bed_stats 允许读取的目录（默认 cwd）
```

代码 sandbox：

```text
SCIPAL_SANDBOX_URL=...                   sandbox worker 地址
SCIPAL_SANDBOX_TOKEN=...                 sandbox worker token
SCIPAL_SANDBOX_ATTESTATION_SECRET=...    sandbox 测试结果 HMAC 签名密钥
SCIPAL_SANDBOX_ATTESTATION_KEY_ID=...    可选 key id
SCIPAL_DSH_ACP_COMMAND=...              可选 DSH ACP stdio 命令（不配置则 DSH provider 禁用）
SCIPAL_BIO_CODE_PROVIDER=local_model    默认本地 provider；设为 dsh 才是显式 opt-in
```

插件：

```text
插件 manifest model_binding 独立声明 provider/model/api_key_ref
api_key_ref 只写 env 变量名，不写真实 key
插件模型调用必须经过 ModelGateway
```

验证：

```bash
python scripts/check_plugins.py
python scripts/multi_model_plugin_smoke.py
python -m unittest tests.test_plugin_model_binding -q
```

## 5. 备份与恢复

```bash
python scripts/personal_backup.py \
  --dsn-env SCIPAL_CORE_DSN --dest-dir backups --label core
```

生成 encrypted pg_dump、config zip 和 manifest；恢复必须显式 `--force`。
`deploy/pg_backup.sh` 负责持续备份 core/corpus/artifacts。

## 6. 常见故障

| 现象 | 检查 | 处理 |
|---|---|---|
| `/api/health` 失败 | `SCIPAL_CORE_DSN`、PostgreSQL 日志 | 检查 DSN/DB；必要时恢复备份 |
| 模型调用被拒 | `SCIPAL_MODEL_GATEWAY_LOCAL_ONLY`、data_class | 本地场景保持 local-only；云端需 public 且符合 export policy |
| 插件加载失败 | `plugin.toml` manifest、`check_plugins.py` | 补齐 kind/data_scopes/health/audit.model_binding |
| 插件模型绑定错 | manifest `api_key_ref` | 只填写 env 变量名并配置对应 env |
| 模型输入含 sample 标识 | `SCIPAL_PSEUDONYM_KEY` / `SCIPAL_PSEUDONYM_STUDY_ID` / `SCIPAL_PSEUDONYM_TEXT_PATTERN` | 配 key 后 gateway 自动替换可识别 token；无前缀 ID 配 pattern 或走 allowlist/chat_record |
| 备份恢复失败 | sha256、pg_restore、passphrase | 校验 manifest；不要覆盖已有数据库；查看 pg_restore stderr |
| 备份恢复演练 | `PostgreSQL-Restore-Drill-2026-12-18.md` | 脚本会拒绝客户端/服务端 major 不一致；演练用 Docker 临时库，不复用生产 passphrase |
| code index 过期 | `code_freshness.py` | fresh/stale/unverified；mark-stale 后执行 code sync/reindex；本地 repo 可用 `schedule_code_revalidation.py --loop` 自动比对 HEAD |
| migration 不一致 | `migration_status.py --check` | 不要跳过迁移；检查 schema 兼容性 |
| DSH 不可用 | 应用是否仍可 `/api/health` | 运行时编排/插件调用不依赖 DSH |

## 7. 日常自检

```bash
python scripts/bootstrap_personal.py --doctor
python scripts/bootstrap_personal.py --smoke
python scripts/public_demo.py
python scripts/check_plugins.py
python scripts/code_freshness.py --max-age-days 30
python scripts/schedule_code_revalidation.py --once --dry-run
python scripts/control_plane_reuse_check.py
```

## 8. Scanpy worker daemon（Windows）

```powershell
powershell -ExecutionPolicy Bypass -File scripts\install_scanpy_worker.ps1 -Start
```

安装脚本注册 `SciPalScanpyWorker` 计划任务；运行脚本读取 `deploy\.env`，
调用 `scripts\run_scanpy_worker.py --poll 2`，日志写入
`logs\scanpy_worker.log`。`SCIPAL_SCANPY_PYTHON` 必须指向独立 scanpy 环境。

当前 smoke 环境 Scheduled Task cmdlet 不可用，安装脚本已回退到 HKCU Run
并验证注册/清理；在可用的 Windows 环境仍需验证实际 Scheduled Task 安装。
