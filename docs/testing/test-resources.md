# Test Resource Control — T3

## Global full-gate lock

`scripts/local_merge_gate.py` acquires:

```text
artifacts/full-gate.lock
```

For the duration of static checks and the full test run. A second full gate
against the same checkout fails with `LOCAL_MERGE_GATE_FAILED` and reports the
existing lock holder. The lock is never deleted silently.

`scripts/run_tests.py --lock` remains available for one test run, using:

```text
artifacts/test-run.lock
```

## Worker budget

```text
CPU cap:  min(4, max(1, cpu_count // 2))
default:  1 worker, or SCIPAL_TEST_WORKERS
perf-eval: capped to 1 (serial GPU/performance suite)
```

Optional memory controls:

```text
SCIPAL_TEST_MEMORY_BUDGET_MB
SCIPAL_TEST_WORKER_MEMORY_MB   default 1024
```

An explicit worker count above the cap fails with a configuration error
instead of oversubscribing the runner.

## Docker and port isolation

The runner sets:

```text
SCIPAL_TEST_RUN_ID
SCIPAL_TEST_DOCKER_PROJECT
```

Each worker gets a project name suffixed with its shard index. Helpers in
`scripts/test_resources.py` provide:

```text
test_run_id()
docker_project_name()
docker_container_name()
free_tcp_port()
```

The Nextflow E2E test uses a unique container name and a project label.
`scripts/local_pg_e2e.py` defaults to a unique container name and an
ephemeral free TCP port; `SCIPAL_TEST_POSTGRES_CONTAINER` and
`SCIPAL_TEST_POSTGRES_PORT` can override them.

## GPU / performance policy

The `perf-eval` suite is capped to one worker. GPU-capable or long-running
evaluation tests must stay in that serial resource class.
