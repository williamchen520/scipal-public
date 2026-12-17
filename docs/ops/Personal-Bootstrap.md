# Personal Bootstrap / Doctor

## 1. 准备环境

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

## 2. 生成配置

```bash
python scripts/config_template.py --check
python scripts/bootstrap_personal.py --init
```

编辑本地 `.env`（不会提交）：

```text
SCIPAL_SECRET_KEY / SCIPAL_URL_SECRET / SCIPAL_PSEUDONYM_KEY 已自动生成随机值
按需填写 SCIPAL_CORE_DSN / SCIPAL_PG_DSN
按需配置 SCIPAL_LLM_PROVIDER / SCIPAL_LLM_MODEL / SCIPAL_HPC_*
```

## 3. Doctor

```bash
python scripts/bootstrap_personal.py --doctor
```

检查项：

```text
Python >= 3.11
.env.example 模板有效
runtime 无硬编码绝对路径
.env 存在
required env 完整
生成的 secret 不是 placeholder
```

## 4. 最小离线 smoke

```bash
python scripts/bootstrap_personal.py --smoke
```

包含：

```text
config template
portability audit
HPC retry offline smoke
```

不会启动服务、不连 PostgreSQL、不提交真实调度器。

## 5. 启动

配置完成后按 README：

```bash
python scripts/migration_status.py --check
python api_server_factory.py
```

如需 worker/站点 runner，按各分册文档启动。
