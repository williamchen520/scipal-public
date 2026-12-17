# Clean Machine Smoke（P0.7）

从干净的 tracked export 验证新机器路径：

```bash
python scripts/clean_machine_smoke.py
```

步骤：

```text
git archive HEAD -> 临时目录（不包含未跟踪的 data/、.env、logs/）
config_template.py --check
bootstrap_personal.py --smoke
public_demo.py
create_app(strict_env=False, bootstrap_tenancy=False, load_plugins=False)
  -> /api/health == 200
```

本 smoke 不连接 PostgreSQL、不调用外部模型、不读取当前机器的本地 data 文件。
离线 app health 使用内存/临时状态，真实启动仍按 `docs/ops/Personal-Bootstrap.md` 配置。
