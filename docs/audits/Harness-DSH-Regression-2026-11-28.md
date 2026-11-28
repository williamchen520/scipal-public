# Harness DSH Regression (Reference Vertical)

日期：2026-11-28
基线：`dev@819cb35`
方式：真实 MCP stdio，不使用进程内函数调用

## 1. 流程

```text
seed trial_reference_clustering
  -> harness_list_trials
  -> harness_submit_trial
  -> reference agent actual (resolution=0.8)
  -> harness_evaluate_run
  -> harness_get_trace
  -> harness_replay_run (resolution=1.0)
  -> read_resource compare
```

## 2. 结果

```json
{
  "tools": [
    "harness_cancel_run",
    "harness_evaluate_run",
    "harness_get_run",
    "harness_get_trace",
    "harness_get_trial",
    "harness_list_trials",
    "harness_replay_run",
    "harness_submit_trial"
  ],
  "run_id": "hrun_837cacc3134a4006",
  "first_status": "failed",
  "first_passed": [false],
  "trace_events": 1,
  "replay_run_id": "hrun_64ba406640f04d2b",
  "replay_status": "completed",
  "changed_assertions": 1,
  "trial_id": "trial_reference_clustering"
}
```

## 3. 说明

```text
第一次 resolution=0.8 -> clusters=4
assertion clusters >= 5 -> failed

replay resolution=1.0 -> clusters=5
assertion clusters >= 5 -> completed

compare -> changed_assertions=1
```

## 4. 边界

```text
真实 MCP stdio 传输
真实 harness DB
reference agent 仍是 synthetic data
DSH GUI profile 尚未挂载
```

## 5. 脚本

```bash
python scripts/harness_dsh_regression.py
```

要求：

```text
SCIPAL_* DSN
SCIPAL_ALLOW_LOOPBACK_DSN=1
```
