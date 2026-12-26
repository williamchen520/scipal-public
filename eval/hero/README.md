# Eval Hero Cases

This catalog contains deterministic golden tasks for the code capability.

## Case formats

```text
code_workbench_hero*.json
  Bad/good code proposals executed against a small test repository.

code_workbench_*_parameters.json
  Source files plus expected effective parameters, critical parameters,
  hidden critical parameters, and parameter defaults.
```

The suite validates every case through `tests/test_eval_hero_suite.py`.
