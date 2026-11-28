# S9: Durable Hypothesis Collect

## Loop

```text
human defines hypothesis / query
  -> POST /api/agent-tasks
       type=hypothesis_collect
  -> agent_tasks queued
  -> worker claims / heartbeats
  -> candidates.collect
  -> hypothesis_search_run completed
  -> hypothesis_candidates status=proposed
  -> human review (accept / reject / defer)
```

The worker does not accept a candidate or create a claim. It only fills the
human review queue.

## Task input

```json
{
  "hypothesis_id": "hyp_...",
  "query": "TP53 neuronal senescence",
  "mechanism_id": "hmech_...",
  "limit": 8
}
```

## Task type

```text
type=hypothesis_collect
mode=research
```

## Result

```json
{
  "kind": "hypothesis_collect",
  "hypothesis_id": "hyp_...",
  "query_id": "hq_...",
  "run_id": "hrun_...",
  "candidates": 3
}
```

## Boundary

```text
worker collects candidates
human reviews candidates
human promotes with explicit claim text
no automatic truth score / hypothesis acceptance
```

## Scheduling

Use the existing durable task API or DSH:

```text
mcp__scipal-scheduler__task_create
  type=hypothesis_collect
  input_json={"hypothesis_id":"...","query":"...","limit":8}
```

The OS-level worker must be running (`scripts/agent_worker_daemon.py`).
