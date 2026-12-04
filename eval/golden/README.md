# Golden snapshots (C-02)

Format:

```json
{
  "name": "evidence.search",
  "request": {"method": "POST", "path": "/api/evidence/search", "body": {"query": "x"}},
  "status": 200,
  "response": {"query": "x", "evidence": [], "sufficient": false}
}
```

Rules:

- Record from a real run, never invent snapshots.
- Volatile fields (`duration_ms`, `request_id`, `trace_id`, ...) are ignored.
- A diff fails the replay; updating a snapshot is an explicit PR action.

Run:

```text
python scripts/replay_golden.py --snapshot eval/golden/evidence_search.json --base-url http://127.0.0.1:5000 --cookie "session=<cookie>"
```

This PR provides the harness only. Golden flows are added after they are
recorded and reviewed.
