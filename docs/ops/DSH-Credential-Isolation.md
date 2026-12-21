# DSH–SciPal Credential Isolation

> Date: 2026-12-16
> Scope: DSH-facing MCP processes and the SciPal API/code-rag boundaries.
> Status: repository-level isolation implemented; OS/container isolation remains a deployment requirement.

## 1. Current repository-level controls

- Mounted MCP servers read only API-facing env keys via `mcp_server/_env.py`; `SCIPAL_CORE_DSN`, `SCIPAL_CODE_DSN`, and `SCIPAL_PG_DSN` are not copied from `SCIPAL_API_ENV_FILE`.
- `mcp_server/code_server.py` forwards to the independent code-rag HTTP service (`SCIPAL_CODE_API_URL`, default `http://127.0.0.1:5010`) and does not import `code_rag` or `psycopg`.
- `packages/dsh-scipal/cordis.patch.yml` does not carry direct DSN/PASSWORD/SECRET/HUMAN_ACTION/API_TOKEN env keys; it may reference `SCIPAL_API_ENV_FILE`, whose MCP loaders are whitelisted.
- `packages/dsh-scipal/mcp-boundary.json` lists the exact mounted tool surface and human-gated tools/actions.
- `require_human_action()` rejects agent principals without a human-action header and writes a best-effort `security/human_action_denied` audit event.

Run the repository gate:

```powershell
.\venv_sciPal_py312\Scripts\python.exe scripts\check_dsh_secret_exposure.py
.\venv_sciPal_py312\Scripts\python.exe scripts\check_dsh_deployment_isolation.py
```

It checks the DSH bundle config, bridge contract, and mounted MCP scripts for direct DB DSNs or code-rag imports. CI runs the same gate for code changes.
`check_dsh_deployment_isolation.py` is a deployment doctor to run inside the
DSH/MCP process environment: it rejects inherited DB DSNs, the human-action
token, and forbidden keys in `SCIPAL_API_ENV_FILE`.

## 2. What is not enforced by this repository

The DSH coding agent runs on the same machine and may have file access to the repo and deployment `.env` files. Repository code cannot prevent that. To make “DSH does not hold DB credentials” a hard boundary, deployment must enforce:

1. Run the DSH process and its MCP children under a dedicated OS user/account.
2. Deny that account read access to `G:/sciPal_deploy/deploy/.env` and other secret files (NTFS ACL/container secret mount); expose only an API-token env file.
3. Keep `SCIPAL_CORE_DSN`/`SCIPAL_CODE_DSN` in the SciPal API and code-rag service processes only; never in DSH or MCP child env.
4. Keep `SCIPAL_HUMAN_ACTION_TOKEN` out of DSH-visible env/config; human action tokens must only be supplied by the human-facing path.
5. Restrict loopback services with separate service accounts or network policies, and rotate tokens after any exposure.
6. If mounted, `scipal-harness` must get only the dedicated harness DB role/DSN, never the full core DSN; it is not in the default bundle profile.

## 3. Validation

```text
scripts/check_dsh_secret_exposure.py: OK
scripts/dsh_bridge_smoke.py (strict DSH version match): PASS
tests.test_dsh_boundary_governance: covers env whitelist, mounted surface, DSN absence, human gates
```
