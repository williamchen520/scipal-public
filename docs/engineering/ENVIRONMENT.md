# 本地开发环境与数据库（交接用）

> 仅列变量名、目标和角色，**绝不记录密码 / token 值**。
> 更新：2026-12-16

## 1. 工作区与 Python

```text
工作区：D:\sciPal
虚拟环境：D:\sciPal\venv_sciPal_py312\Scripts\python.exe
```

项目 Python 是 3.12；不要用系统 Python 跑测试（可能缺 Flask / psycopg 依赖）。

## 2. 本地 PostgreSQL

本地数据库经 Docker 端口映射到 `127.0.0.1:5433`。本地环境文件路径：

```text
G:\sciPal_deploy\deploy\.env
```

启动脚本会把 DSN 中的 `@host.docker.internal:5433/` 替换为 `@127.0.0.1:5433/`。该文件含密钥，**不得提交、不得复制到文档或日志**。

### DSN 角色速查（仅变量名）

| 变量 | 目标库 | 角色（示例） | 用途 |
|---|---|---|---|
| `SCIPAL_PG_DEV_OWNER_DSN` | `scipal_dev` | `scipal_dev_owner` | 本地测试库，有 `public` CREATE 权限 |
| `SCIPAL_CORE_DSN` / `SCIPAL_PG_DSN` / `SCIPAL_PG_ADMIN_DSN` | `scipal_core` | `scipal_core_app` | 应用运行角色；无 `public` CREATE 权限 |
| `SCIPAL_PG_OWNER_DSN` / `SCIPAL_PG_INGEST_DSN` | `scipal_rebuild` | `scipal_corpus_writer` | corpus 写角色，不等于 core owner |
| `SCIPAL_PG_MAIN_READ_DSN` / `SCIPAL_PG_CORPUS_DSN` | `scipal_rebuild` | `scipal_corpus_reader` | corpus 只读 |

> `SCIPAL_PG_ADMIN_DSN` 在当前环境文件里实际连的是 `scipal_core_app`，不要仅凭变量名当成超级用户。

## 3. 本地加载环境（手写命令）

PowerShell 示例（不打印值）：

> `G:\sciPal_deploy\deploy\.env` 是本机路径；换机器/新 worktree 时改用该机器实际的本地环境文件或由启动脚本导出的环境变量，不要把该路径当成通用事实。没有环境文件时，明确记录“跳过依赖 DB 的测试”，不要伪造通过。

```powershell
$envFile = 'G:\sciPal_deploy\deploy\.env'
foreach ($line in Get-Content $envFile) {
  if ($line -match '^(SCIPAL_(CORE_DSN|PG_DEV_OWNER_DSN|PG_OWNER_DSN|PG_DSN))=') {
    $name = $Matches[1]
    $value = ($line -replace '^[^=]+=', '') -replace '@host\.docker\.internal:5433/', '@127.0.0.1:5433/'
    Set-Item -Path "Env:$name" -Value $value
  }
}
$env:SCIPAL_ALLOW_LOOPBACK_DSN = '1'
```

## 4. 执行 migration

迁移文件头部的 `# sql_guard: allow-file` 是 `sql_guard.py` 的标记，不是 PostgreSQL 注释；`scripts/apply_pg_migration.py` 现在会在执行前剥离这些标记行（已有单测）。

```powershell
# 以 scipal_dev（测试库）为例，必须使用有 CREATE 权限的 DSN
.\venv_sciPal_py312\Scripts\python.exe scripts\apply_pg_migration.py `
  --sql deploy\sql\127_bio_tool_inspection_memory.sql `
  --pg-dsn $env:SCIPAL_PG_DEV_OWNER_DSN --apply
```

验证表、索引、授权：

```python
import os, psycopg
with psycopg.connect(os.environ["SCIPAL_PG_DEV_OWNER_DSN"]) as pg:
    print(pg.execute("select to_regclass('public.bio_tool_inspection_episodes'), to_regclass('public.bio_tool_inspection_skills')").fetchone())
```

注意：

- 2026-12-16 已把 127 migration 执行到 `scipal_dev`（2 表 / 5 索引 / 授权验证通过）。
- `scipal_core` 已于 2026-12-16 通过 PostgreSQL 容器的超级用户角色 `scipal` 执行 127 migration 并验证（2 表 / 5 索引 / 授权通过）；应用 DSN 仍无 CREATE 权限，不要把应用角色用于 DDL。
- 不执行 `DROP` / `TRUNCATE` / 无 WHERE `DELETE`；回滚需人工确认。

## 5. 常见测试环境缺口

- 全量测试中 8 个导入/解析测试报 `SCIPAL_CORE_DSN is not configured`：这是环境未配置，不是代码回归；配置对应 DSN 后重跑。涉及的测试类/用例：
  - `test_import_fallback.FallbackTests`（3 个）
  - `test_import_lanes.LaneTests`（3 个）
  - `test_md_parser.MarkdownParserTests`（1 个）
  - `test_papers_downloads_routes.PapersDownloadTests`（1 个）
- `tests.test_rag_control.RagRegistryTests.test_manifests_are_hashable` 当前基线为 `4 != 3`（预存差异）；不要为了过测试改断言，需单独排查 manifest 来源。
- 本地 `dev` 分支可能落后/分叉；新工作从 `github/dev` 切分支：

```powershell
git fetch github dev
git switch -c <new-branch> github/dev
```

## 6. 生成物与门禁命令

```powershell
.\venv_sciPal_py312\Scripts\python.exe scripts\validate_arch.py
.\venv_sciPal_py312\Scripts\python.exe scripts\migration_status.py --check
.\venv_sciPal_py312\Scripts\python.exe scripts\sql_guard.py deploy\sql\127_bio_tool_inspection_memory.sql
.\venv_sciPal_py312\Scripts\python.exe scripts\check_insert_idempotency.py
.\venv_sciPal_py312\Scripts\python.exe scripts\generate_all.py --check
```
