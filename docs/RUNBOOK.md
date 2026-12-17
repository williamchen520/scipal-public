# Production Runbook (draft)

> Status: operational draft, 2026-11-20.
> Scope: single-host Docker Compose deployment.
> This is not a claim of 24/7 production support.
> Personal single-user operation: [Personal Runbook](ops/Personal-Runbook.md).

## 1. Start

```bash
cd D:\sciPal
cp deploy/.env.example deploy/.env   # first time only
# edit deploy/.env: secrets, LLM, SCIPAL_PG_DSN
docker compose -f deploy/docker-compose.yml up -d --build
```

Check:

```bash
docker compose -f deploy/docker-compose.yml ps
curl -fsS http://127.0.0.1/api/health
```

Expected: app, PostgreSQL, Caddy, watch-cron, code-api dependencies healthy.

## 2. Stop

Preserve volumes and data:

```bash
docker compose -f deploy/docker-compose.yml down
```

Do **not** use `down -v` unless you intend to delete named volumes. Stop a
single service:

```bash
docker compose -f deploy/docker-compose.yml stop app
```

## 3. Deploy a new revision

```text
1. record current git SHA: git rev-parse HEAD
2. run tests and contract checks
3. build images
4. start with the same compose file
5. check /api/health and one read path
6. keep the previous SHA and image layer available for rollback
```

```bash
git rev-parse HEAD > artifacts/deployed-sha.txt
python -m unittest discover -s tests -p "test_*.py"
docker compose -f deploy/docker-compose.yml up -d --build
curl -fsS http://127.0.0.1/api/health
```

## 4. Rollback

There is currently **no automated application rollback button**. The safe
manual procedure is:

```text
1. stop app:      docker compose ... stop app
2. checkout the last known-good SHA in a separate worktree
3. rebuild:       docker compose ... up -d --build app
4. verify:        /api/health + one known query
```

Database migrations are treated as forward-only unless an explicit down
migration exists. Do not roll back the application image against a newer
schema without checking migration compatibility.

## 5. Failure triage by layer

| Layer | First check | Typical cause |
|---|---|---|
| Client / DSH MCP | MCP server list, tool call error | stale plugin config, missing token |
| Caddy / TLS | `docker compose logs caddy` | certificate, DNS, upstream down |
| Flask app | `logs/app`, `/api/health` | import error, DB DSN, missing env |
| PostgreSQL | `pg_isready`, connection count, disk | pool exhaustion, migration lock, disk |
| Retrieval | `/api/evidence/search`, index counts | FTS/vector index missing, stale corpus |
| LLM / reranker | provider timeout, GPU memory | API key, rate limit, OOM |
| Watch / ingest | `logs/watch-cron`, queue depth | scheduler stuck, duplicate job, disk |
| Files | `documents/`, mount permissions | volume not mounted, permission denied |

Useful commands:

```bash
docker compose -f deploy/docker-compose.yml logs -f app
docker compose -f deploy/docker-compose.yml logs -f watch-cron
docker compose -f deploy/docker-compose.yml exec app python -c "import api_server; print('import ok')"
```

## 6. Backup and restore

Backup:

```bash
bash deploy/backup.sh
```

The backup destination, retention, and restore test must be recorded in the
deployment log. A backup that has never been restored is not a verified backup.

## 7. Known operational gaps

```text
no automated rollback
5xx/auth-probe webhook implemented; queue/backup/disk via `scripts/alert_health.py`; P95 optional; systemd timer in `deploy/systemd/` (operator must enable)
no deployment event table; rollback_time_hours is null
health P95 gate via `scripts/perf_gate.py --profile health`; retrieval P95 is diagnostic
```

## 8. Escalation

```text
1. preserve logs and current SHA
2. stop writes if data integrity is at risk
3. restore last verified backup only after confirming schema compatibility
4. record incident start/end, failed layer, and rollback time
```
