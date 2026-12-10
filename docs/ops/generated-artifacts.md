# 生成产物与基线纪律

## 一个命令

```bash
python scripts/generate_all.py --write
python scripts/generate_all.py --check
```

顺序固定：

```text
codemap -> code-map -> code-graph -> spec -> checklist
```

`pre-commit` 只调用 `--check`，不再分别检查 code-map 和 code-graph。

## 基线

`scripts/check_baselines.py --accept-worse` 现在要求：

```text
SCIPAL_BASELINE_APPROVED=1
```

并且只在专门的 baseline PR 里使用。feature PR 不允许顺手接受回归；
否则 modules / parse_errors / production_lines 会逐步被磨平。

## PR 流程

1. feature PR 只跑 `check_baselines.py`，不写 baseline。
2. baseline 变化单独开 PR，说明每一项上升的原因。
3. `generate_all --check` 必须在提交前通过。
