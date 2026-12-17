# DSH Plugin Loop（P1.2）

一次真实 Personal 巡检器规则闭环：

```text
tool = scripts/check_plugins.py
rule = manifest declaration check
```

## Patch

`check_plugin()` 现在要求 TOML 插件 manifest 声明：

```text
kind
data_scopes
health
audit.required = true
capabilities
```

缺少声明时巡检失败。

## Tests

```bash
python -m unittest tests.test_check_plugins -q
python scripts/check_plugins.py
```

当前结果：

```text
plugins=3 errors=0
```

## Candidate release

```text
docs/ops/candidates/DSH-2026-12-17-check-plugins-declarations.json
```

字段：

```text
candidate_id
tool
patch.files
tests.commands
tests.status=passed
status=candidate
requires_human_approval=true
promoted=false
```

DSH 是维护者侧构建工具；该候选不会自动进入运行时 ToolRelease，仍需人类审批。
