# Pi / TS Agent Integration Plan

> Date: 2026-12-22  
> Status: active; T0/T1/T2/T3/T4/T5 baseline DONE (safety/cost telemetry limited)  
> Scope: use Pi Agent / TS Agent as a provider runtime, not as SciPal authority  
> SAG2 literature experiment is paused and is not part of this plan

## 1. Position

```text
TS Agent = agent runtime/provider
SciPal = authority, BioContextPack, evidence, tool gateway, approval and audit
```

Pi/TS Agent may own:

```text
turn / step / tool loop
provider session
provider-side compaction
streaming and events
extensions / skills
```

SciPal continues to own:

```text
BioContextPack and context_digest
case / run / task state
evidence refs and claim state
ToolContract / ToolRelease / critical parameters
human gate and approval
sandbox, tests and audit chain
```

## 2. Non-goals

```text
no authority DB access for TS Agent
no raw patient data in provider session
no automatic claim/evidence approval
no direct ToolContract mutation
no replacement of SciPal scheduler/worker for durable jobs
no SAG2 execution in this plan
```

## 3. Integration shape

```text
SciPal CodeAuthoringRequest
  -> Local provider path or external TS Agent provider
  -> provider_handoff(BioContextPack)
  -> TS Agent command over JSON stdio
  -> provider final text/proposal
  -> SciPal proposal gate / sandbox / tests / review
```

The first provider contract is deliberately narrow:

```text
Python Python provider command receives one JSON request on stdin
it returns one JSON object on stdout with a "text" field
the text is parsed by the existing proposal parser
SciPal retains proposal validation, citations and gates
```

## 4. Work plan

| ID | Work item | Output | Acceptance | Priority | Status |
|---|---|---|---|---|---|
| T0 | Freeze integration plan | this plan + boundaries | scope and non-goals explicit | P0 | DONE |
| T1 | TS Agent provider boundary | `TsAgentCodeAuthoringProvider` JSON-stdio adapter + factory branch | configured command runs; same BioContextPack prompt; no DSN env; tests pass | P0 | DONE |
| T2 | Pi Agent runtime bridge | external bridge command using Pi Agent session/compaction | real Pi TS Agent command consumes protocol | P0 | DONE |
| T3 | Tool gateway and session policy | SciPal-only tool surface, allowlist, sandbox, no DB credentials | provider cannot reach authority DB or bypass approval | P0 | DONE |
| T4 | Session/audit binding | session_id / agent_version / context_digest in trace | one provider run can be reconstructed | P1 | DONE |
| T5 | Evaluation | golden code tasks comparing local/DSH/TS Agent | quality, latency, tool safety and cost reported | P1 | DONE (baseline) |

## 5. T1 implementation evidence

```text
services/agents/ts_agent.py
  TsAgentCodeAuthoringProvider
  SCIPAL_TS_AGENT_COMMAND
  JSON stdin/stdout protocol: scipal.ts-agent.v1
  strips DB/human-action env keys before subprocess
  reuses LocalCodeAuthoringProvider proposal/context path

services/agents/bio_code.py
  build_code_authoring_provider(provider="ts_agent", ts_agent_command=...)

tests/test_ts_agent_provider.py
  fake TS Agent command over stdio
  context pack presence in prompt
  missing command disabled
  factory selection
```

T2/T3 design table: [2026-12-22-ts-agent-t2-t3-design.md](2026-12-22-ts-agent-t2-t3-design.md).

## 5.1 T4 implementation evidence

```text
services/governance/ts_agent_audit.py
  record_ts_agent_session_bound()
  action=ts_agent.session.bound
  metadata: provider / agent_version / session_id / context_id / context_digest
  task_id / run_id / object_digest binding
tests/test_ts_agent_audit.py: 6 tests, OK
```

## 5.2 T5 evaluation harness

```text
services/agents/ts_agent_eval.py
  load_golden_tasks()
  evaluate_provider()
  run_provider_benchmark()
  metrics: success/citation/target-scope/latency/p95/estimated-tokens
  tool_safety: denied/authority attempts
  reported_cost_usd when supplied by provider
tests/test_ts_agent_eval.py: 3 tests, OK
```

CLI runner:

```text
scripts/bench_ts_agent_providers.py
  --provider local_model|dsh|ts_agent
  --tasks eval/code_rag_tasks.jsonl
  --dsh-command / --ts-agent-command
  --allow-cloud (public fixture only)
  uses CodeIntelligence fixture search
```

Local baseline (3 golden tasks, public fixture):

```text
eval/results/ts_agent_providers_local.json
local_model: success_rate 1.0, citation_rate 1.0,
             target_scope_rate 1.0, mean_latency_ms 1382.38
eval/results/ts_agent_providers_dsh.json
dsh: success_rate 1.0, citation_rate 1.0,
     target_scope_rate 1.0, mean_latency_ms 20333.53
eval/results/ts_agent_providers_ts_agent.json
ts_agent: success_rate 1.0, citation_rate 1.0,
          target_scope_rate 1.0, mean_latency_ms 14875.03
eval/results/ts_agent_providers_executed.json
test_pass_rate: local_model 0.0, dsh 0.6667, ts_agent 0.6667
```

Details: [TS-Agent-Provider-Evaluation-2026-12-22.md](../ops/TS-Agent-Provider-Evaluation-2026-12-22.md).

The three-provider proposal, latency and sandbox-test baseline is recorded.
Provider-side audit and cost telemetry remain explicit limitations; the
safety/cost columns are placeholders, not production measurements.

## 6. Hard boundaries for T2/T3

```text
TS Agent must not receive SCIPAL_*_DSN or SCIPAL_HUMAN_ACTION_TOKEN
TS Agent must use SciPal tool gateway for CodeRAG/evidence/workspace access
TS Agent must return proposals/answers, not perform approval
provider compaction must preserve context_digest and evidence_refs
session persistence must be redacted and retention-bounded
extensions/skills require allowlist and version pinning
```

## 7. References

- [Pi Agent](https://pi.dev)
- [pi-agent-core](https://www.npmjs.com/package/@earendil-works/pi-agent-core/v/0.82.0)
- [BioAgent context design](2026-12-21-bio-agent-context-design.md)
