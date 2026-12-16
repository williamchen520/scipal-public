# DSH Version Lock and Bridge Gate

## Current tested combination

```text
DSH:            24.22.3
channel:        stable
plugin:         @local/dsh-scipal 1.0.0
bridge:         packages/dsh-scipal/bridge-contract.json (contract_version 1)
```

DSH has no LTS channel yet. Treat it as a replaceable orchestrator, not as the
authority for SciPal evidence.

## Rule

```text
Do not auto-upgrade DSH during an experiment.
Upgrade only through the bridge gate below.
```

The installed DSH uses:

```text
resources/app-update.yml
provider: generic
channel: nightly
```

So an unattended update can change the plugin/MCP config schema without notice.

## Bridge contract

`packages/dsh-scipal/bridge-contract.json` records the tested DSH version, the
MCP server names, and the required tool names.

The contract is deliberately external to DSH. If a future DSH release changes
its own bundle schema, the SciPal HTTP API, CLI, worker, and databases remain
usable.

## Smoke test

From `D:\sciPal`:

```powershell
python scripts/dsh_bridge_smoke.py
```

It starts each MCP server over stdio, verifies the contract tools, and calls
one safe tool per server.

Current result (2026-12-16, smoke with version match):

```text
PASS scipalhello
PASS scipal-search
PASS scipal-generate
PASS scipal-guard
PASS scipal-paper
PASS scipal-scheduler
PASS scipal-hypothesis
PASS scipal-artifact
PASS scipal-code
PASS scipal-data
```

The scheduled/dispatch `eval.yml` workflow on the self-hosted Windows runner
runs the same strict `dsh_bridge_smoke.py` step. Ubuntu CI runs the
contract/version unit tests only (no DSH GUI/runtime available there).

`scipal-scheduler`, `scipal-code`, and `scipal-data` are checked for tool
listing only; their smoke calls would write task/artifact state.

## Upgrade procedure

```text
1. Record current DSH version: DeepSeek Harness.exe --version
2. Export/snapshot the DSH profile and cordis.patch.yml
3. Update DSH
4. Start Docker Desktop and confirm deploy-app-1 is healthy
5. Run: python scripts/precheck_dsh_bundle.py (now verifies installed DSH version against bridge-contract)
6. Run: python scripts/dsh_bridge_smoke.py
7. In DSH, confirm the scipal-* servers and tools are visible
8. Update tested_dsh_version only after steps 5-7 pass
```

If step 5 fails, restore the previous DSH installer and profile before doing
research work.

## Rollback

Keep:

```text
DSH installer for the tested version
snapshot of the DSH profile
copy of packages/dsh-scipal/cordis.patch.yml
```

Do not rely on the updater to offer a downgrade.

## Known operational dependency

The MCP servers call the SciPal API at `127.0.0.1:5000`.

If Docker Desktop was stopped, start it and wait for:

```text
deploy-app-1  healthy
```

before running the bridge smoke. A DSH restart on this machine has previously
stopped Docker Desktop as a side effect.
