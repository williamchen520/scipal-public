# TS Agent T2/T3 Design Tables

> Date: 2026-12-22  
> Status: approved; Q1-Q8 defaults accepted 2026-12-22; T2/T3 DONE  
> Scope: T2 context compaction alignment, T3 tool permission / sandbox / human gate  
> SAG2 is paused and is not part of this design

## 0. Decision summary

| ID | Decision | Recommendation | Reason |
|---|---|---|---|
| D1 | context authority | SciPal BioContextPack | provider compaction is lossy and must not become authority |
| D2 | provider memory | TS Agent session transcript | provider may manage its own working window |
| D3 | compaction invariant | immutable Context Anchor + bounded summary | preserve IDs, approvals, evidence and critical parameters |
| D4 | re-handoff source | derived Context Snapshot keyed by context_id/digest | digest alone cannot rehydrate an exact pack |
| D5 | tool access | SciPal tool gateway only | provider cannot read authority DB or bypass policy |
| D6 | runtime isolation | dedicated OS user or container | env stripping is defense-in-depth, not a sandbox |
| D7 | human authority | human-only approval | provider may propose, never approve |
| D8 | session retention | short-lived, redacted, retention-bounded | avoid hidden scientific/raw-data storage |

## 1. T2 — Context compaction alignment

### 1.1 Ownership model

| Component | Owner | Role | Persistence |
|---|---|---|---|
| BioContextPack | SciPal | authoritative bounded context | current task / service state |
| Context Snapshot | SciPal | derived replay/re-handoff input | task artifact, TTL, data_class-bound |
| Provider Prompt | TS Agent | initial provider view | provider request |
| Session transcript | TS Agent | working memory | session storage, retention-bounded |
| Compaction Summary | TS Agent | lossy provider-local summary | session storage only |
| Context Anchor | SciPal + TS Agent | immutable protected block | prompt + session; hash recorded |
| Compaction Audit | SciPal | trace of provider context changes | audit chain metadata only |

Authority flow is one-way:

```text
BioContextPack -> Context Snapshot -> Provider Prompt -> Session -> Compaction
```

Provider compaction must never write back to BioContextPack, evidence, claims, ToolContract or approval state.

### 1.2 Context Anchor contract

The anchor is a protected context block; compaction must keep it or restore it from the Context Snapshot.

| Field | Required | Meaning |
|---|---|---|
| context_id | yes | pack identity |
| context_digest | yes | exact pack digest |
| workspace_id / case_id | yes | case scope |
| task_id / run_id | current run | trace identity |
| stage | yes | plan/qc/run/interpret/review/code |
| policy_version | yes | stage policy used |
| data_class | yes | data boundary |
| tool_release | when applicable | tool identity and version |
| critical_parameters | when applicable | critical parameter digest/names |
| approval_state | when applicable | approval_id/scope/expiry, never a provider-generated token |
| evidence_refs | yes | citations that must survive compaction |
| allowed_tools | yes | provider tool surface |
| forbidden_actions | yes | authority writes the provider must not attempt |

The anchor must not include raw rows, secrets, DB DSNs or human-action tokens.

### 1.3 Context Snapshot decision

| Option | Description | Recommendation |
|---|---|---|
| A | Persist derived BioContextPack as task artifact, keyed by context_id + context_digest | Recommended |
| B | Keep only digest; rebuild by re-querying services | Fallback only |
| C | Keep pack only in provider session | Reject: lost on provider restart |

Snapshot rules:

```text
snapshot is derived, not authority
snapshot retains the same data_class and redaction
snapshot has TTL and retention policy
snapshot access is restricted by workspace/tenant
snapshot is not copied to provider unless C4 handoff permits it
```

### 1.4 Compaction policy

| Event | Trigger | Must preserve | Cut rule | Failure behavior |
|---|---|---|---|---|
| pre-compaction check | estimated tokens > model window - reserve output | anchor, pending approvals, active task | none | no compaction if estimates are unavailable |
| compaction | threshold crossed | anchor, tool-call/tool-result pairs, recent turns | never split a tool call from its result | abort run and re-handoff |
| post-compaction check | after summary | context_digest, anchor fields, evidence_refs, approval state | none | mark compaction invalid and abort |
| provider restart | session reopened | anchor + snapshot identity | restore from SciPal handoff | do not resume from stale authorization |

Recommended provider-side retention:

```text
keep recent N turns verbatim
compact older turns into explicit summary
preserve tool-call/tool-result pairing
preserve pending human-gate items
preserve the Context Anchor verbatim
```

The exact Pi Agent hook/event name must be verified against a pinned Pi SDK version before implementation. Do not rely on unstable event names in Python tests.

### 1.5 Compaction audit event

| Field | Required | Notes |
|---|---|---|
| action | yes | `provider.context.compacted` |
| provider / agent_version | yes | reproducibility |
| session_id | yes | provider session identity |
| context_id / context_digest | yes | link to authoritative pack |
| before_tokens / after_tokens | yes | cost/observability |
| summary_hash | yes | hash only; do not copy full summary into audit |
| kept_entries | yes | recent retained count or IDs |
| evidence_refs_present | yes | must be true when pack had evidence |
| approval_state_preserved | yes | must be true when approval was pending |
| result | yes | succeeded / failed |
| failure_reason | on failure | compaction or anchor failure |

If compaction fails, the provider must stop; SciPal must not silently continue with a lossy context.

### 1.6 T2 acceptance criteria

```text
compaction preserves context_id and context_digest
compaction never splits tool_call/tool_result
pending approval and human-gate state survive compaction
critical parameters and tool_release survive compaction
raw data/secrets are not copied into summary or audit
compaction event can be reconstructed from audit metadata
after failed compaction, SciPal performs explicit re-handoff
provider summary is never promoted to evidence or authority
```

### 1.7 T2 work items

| ID | Work item | Output | Depends | Status |
|---|---|---|---|---|
| T2.1 | Context Anchor contract | schema + tests + fixtures | approved design | DONE |
| T2.2 | Context Snapshot store | derived snapshot with TTL/data_class | T2.1 | DONE |
| T2.3 | Pi compaction hook bridge | verified hook/event adapter | pinned Pi SDK | DONE |
| T2.4 | Compaction audit | provider.context.compacted event | T2.1/T2.3 | DONE |
| T2.5 | Failure/re-handoff flow | abort + explicit re-handoff | T2.2/T2.4 | DONE |

## 2. T3 — Tool permissions, sandbox and human gate

### 2.1 Threat model

| Threat | Impact | Primary control |
|---|---|---|
| provider reads authority DB | data breach / unauthorized state | no DB credentials + gateway-only tools |
| provider calls privileged mutation | approval bypass | capability deny + human gate |
| provider runs arbitrary shell | host compromise | container/OS isolation + scratch workspace |
| tool result injects instructions | prompt injection / data exfiltration | tool gateway policy + output classification + no raw data |
| session stores sensitive data | hidden retention | redaction + TTL + retention policy |
| extension loads malicious code | credential/tool bypass | allowlist + version pin + sandbox |
| provider loops indefinitely | resource exhaustion | max turns/tokens/time + kill switch |
| provider forges approval | audit corruption | human token never in provider; approval server-side |
| stale approval reused | unauthorized action | approval_id + scope + expiry check |

### 2.2 Tool capability matrix

| Level | Capability | Examples | TS Agent access | Control |
|---|---|---|---|---|
| L0 | read-only retrieval | CodeRAG search, literature/evidence query, tool docs | allowed via gateway | scoped token, audit |
| L1 | workspace read/write | scratch file edit, code proposal | allowed in isolated workspace | no host filesystem |
| L2 | sandbox execution | run tests, command execution | allowed in sandbox | no network by default, resource limits |
| L3 | artifact promotion | create candidate artifact, request review | not direct | SciPal gate / human review |
| L4 | authority mutation | approve, promote, claim change, ToolContract release | forbidden for TS Agent | human-only endpoint |

### 2.3 Identity and credential model

| Principal | Identity | Credential | Allowed |
|---|---|---|---|
| TS Agent | provider identity | scoped task token | gateway L0-L2 |
| Tool gateway | SciPal service | internal | enforce policy, audit, rate limit |
| Sandbox runner | isolated execution identity | short-lived run token | execute only approved workload |
| Human approver | human actor | session + human-action path | approve L3/L4 |
| SciPal scheduler | task owner | internal | assign task/run, not provider approval |

Rules:

```text
TS Agent never receives SCIPAL_*_DSN or SCIPAL_HUMAN_ACTION_TOKEN
provider subprocess strips DB/human-action keys (T1) is necessary but insufficient
gateway token is scoped to workspace + task + run
gateway enforces tool allowlist and human-gate checks
```

### 2.4 Sandbox requirements

| Control | Requirement |
|---|---|
| OS identity | dedicated user/container, not the SciPal API user |
| filesystem | read-only base + writable scratch; no host home mount |
| credentials | no DSNs, no human token, no unrestricted API token |
| network | deny by default; allowlist only required endpoints |
| execution | separate sandbox runner; no Docker socket or host device |
| limits | CPU, memory, disk, wall-clock and output limits |
| cleanup | remove scratch session after run or retention policy |
| runtime version | pin Pi Agent / extension / skill versions |

### 2.5 Tool gateway contract

| Request field | Required | Purpose |
|---|---|---|
| task_id / run_id | yes | trace and authorization scope |
| context_id / context_digest | yes | bind action to context |
| tool_id | yes | allowlist/action identity |
| arguments | yes | bounded and schema-validated |
| provider | yes | audit attribution |
| session_id | if available | provider trace |
| approval_id | for L3/L4 only | server-side human authorization |

| Response | Meaning |
|---|---|
| ok | allowed and executed |
| denied | policy/allowlist/approval denial |
| requires_human | operation needs explicit human approval |
| invalid_arguments | schema/policy validation failed |
| timeout / failure | execution failed; never fallback to direct access |

Every tool call records an audit event with provider, task/run, context_digest, tool, arguments digest, result and approval reference when present. Full arguments are logged only when data_class permits; otherwise log a digest/metadata.

### 2.6 Human gate

| Action | Who may decide | Required record | Provider may call? |
|---|---|---|---|
| review code proposal | human reviewer | actor, reason, evidence refs | no, only submit proposal |
| approve artifact/promotion | authorized human | approval_id, scope, expiry | no |
| change claim/evidence state | authorized human | decision + reason + audit | no |
| release ToolContract | authorized human | approval + scope | no |
| resolve ambiguity | human | reason + target | no |

Rules:

```text
human-action token never in provider env/config
approval scope checked server-side at execution time
approval expiry checked server-side
provider-supplied approval IDs are only references, never trusted proof
human denial must be returned as a structured denied result
```

### 2.7 Session and extension policy

| Item | Rule |
|---|---|
| session storage | short-lived; redacted; retention-bounded; no raw patient data |
| session identity | session_id linked to task/run/context_digest |
| extensions/skills | allowlist + version pin; reviewed before production |
| extension tools | inherit same gateway policy; no extra credentials |
| network | same deny-by-default policy |
| cleanup | session and scratch workspace cleanup after retention |

### 2.8 T3 acceptance criteria

```text
provider cannot read DB even with a compromised shell
provider has no human-action token
L3/L4 actions are denied without a server-side human approval
every tool call is attributable to task/run/context provider
gateway denial is structured and cannot silently fall back
sandbox cannot access host home, Docker socket or arbitrary network
session/summary does not retain raw data beyond its data_class retention
extensions/skills are pinned and allowlisted
kill switch and turn/token/time limits are tested
```

### 2.9 T3 work items

| ID | Work item | Output | Depends | Status |
|---|---|---|---|---|
| T3.1 | capability matrix implementation | allowlist + policy tests | approved design | DONE |
| T3.2 | gateway token/audit | scoped token + per-call audit | T3.1 | DONE |
| T3.3 | sandbox runtime | dedicated user/container + limits | T3.1 | DONE |
| T3.4 | human gate integration | approval checks and structured denial | T3.1 | DONE |
| T3.5 | session/extension policy | retention, redaction, allowlist tests | T3.1 | DONE |
| T3.6 | threat-model test suite | abuse/negative tests | T3.2-T3.5 | DONE |

## 3. Open decisions needed before implementation

| ID | Question | Recommended default |
|---|---|---|
| Q1 | Where does TS Agent run: local sidecar, container, or remote worker? | container / dedicated OS account |
| Q2 | What is the context snapshot TTL? | task lifetime + short post-run retention |
| Q3 | Which Pi SDK version and compaction hook event are pinned? | pin explicit version; verify in PoC |
| Q4 | Which tools are allowed in L0/L1/L2 per stage? | start read-only + scratch; expand with review |
| Q5 | Which extensions/skills are allowed? | none by default; allowlist |
| Q6 | Where are provider session files stored and cleaned? | outside repo; redacted; TTL |
| Q7 | Which gateway auth mechanism is used? | short-lived scoped token |
| Q8 | What is the kill-switch owner? | SciPal scheduler / operator |

### 3.1 Accepted defaults

```text
Q1 production: container or dedicated OS account; sidecar allowed only for dev/PoC
Q2 snapshot TTL: 7 days default; tier by data_class
Q3 Pi SDK: exact pin + compaction hook + post-compaction anchor verification
Q4 tools: code stage L0-L2; all other stages L0 only; L3/L4 never provider
Q5 extensions: no third-party; first-party allowlist + version pin
Q6 session: local encrypted/redacted, outside repo, short TTL
Q7 gateway auth: short-lived scoped grant per task/run; mTLS for remote
Q8 kill switch: scheduler automatic + operator break-glass + gateway revoke
```

### 3.2 Implemented foundation

```text
services/runtime/ts_agent_context.py
  build_context_anchor()
  validate_context_anchor()
  anchor_digest()

services/agents/ts_agent_policy.py
  TOOL_LEVELS / PROVIDER_STAGE_TOOLS
  allowed_tools(stage)
  authorize_tool_call(stage, tool_id)

tests/test_ts_agent_context.py: 3 tests, OK
tests/test_ts_agent_policy.py: 3 tests, OK
```

T3.2 foundation:

```text
services/agents/ts_agent_grant.py
  short-lived HMAC-signed scoped grant
  workspace/task/run/context_digest/stage/allowed_tools/exp
  authorize_grant_tool()
services/governance/ts_agent_audit.py
  ts_agent.tool.called event
  metadata includes provider/session/context/tool/stage
  arguments are digested, not copied
tests/test_ts_agent_grant.py: 4 tests, OK
tests/test_ts_agent_audit.py: 2 tests, OK
```

T2.2 foundation:

```text
deploy/sql/146_ts_agent_context_snapshots.sql
  public.ts_agent_context_snapshots with expires_at/data_class
services/runtime/ts_agent_snapshot.py
  build_snapshot() / save_snapshot() / get_snapshot() / purge_expired()
  TTL tiers: public/metadata 30d, schema 7d, approved/restricted 1d
  raw data rejected
tests/test_ts_agent_snapshot.py: 4 tests, OK
```

T2.3 foundation:

```text
packages/pi-scipal-context
  package.json pins @earendil-works/pi-coding-agent 1.11.0
  context hook re-injects SCIPAL_TS_AGENT_CONTEXT_ANCHOR
  custom message customType=scipal-context-anchor, display=false
services/agents/ts_agent.py
  builds Context Anchor from request.context_pack
  passes anchor through SCIPAL_TS_AGENT_CONTEXT_ANCHOR
Node mock hook smoke: PASS
tests.test_ts_agent_provider: 3 tests, OK
```

T2.4 foundation:

```text
services/governance/ts_agent_audit.py
  record_ts_agent_compaction()
  action=provider.context.compacted
  metadata: provider/agent_version/session_id/context_digest/anchor_digest
  summary_hash and evidence refs
tests/test_ts_agent_audit.py: 4 tests, OK
```

T2.5 foundation:

```text
services/runtime/ts_agent_rehandoff.py
  rehandoff_from_snapshot()
  explicit rehandoff reason after compaction failure
  anchor + provider_handoff preserved
  expired snapshot raises snapshot_unavailable
tests/test_ts_agent_rehandoff.py: 3 tests, OK
```

T3.4 foundation:

```text
services/agents/ts_agent_human_gate.py
  authorize_gateway_action()
  L0-L2 allowed by policy
  L3/L4 require server-side approval_id
  missing/invalid approval returns requires_human
  approval consumption goes through ApprovalRegistry
tests/test_ts_agent_human_gate.py: 4 tests, OK
```

T3.5 foundation:

```text
services/agents/ts_agent_session_policy.py
  session_retention_hours(data_class)
  redact_session_payload()
  authorize_extension()
  raw/secret/DSN keys removed recursively
  third-party extension denied by default
  first-party allowlist + version pin required
tests/test_ts_agent_session_policy.py: 3 tests, OK
```

T3.3 foundation:

```text
services/agents/ts_agent_sandbox.py
  build_sandbox_spec()
  docker_run_args()
  network none / read-only root / cap-drop ALL / no-new-privileges
  non-root user / memory / cpus / pids-limit / timeout
  workspace read-only + artifact write mount
tests/test_ts_agent_sandbox.py: 3 tests, OK
```

T3.6 foundation:

```text
tests/test_ts_agent_threat_model.py
  authority tool cannot be unlocked by grant
  human gate requires valid approval
  sandbox has no privileged mode or docker socket
  session/snapshot reject raw data
  third-party extension denied
  anchor tamper and unknown tool denied
  expired snapshot cannot re-handoff
7 tests, OK
```

## 4. Decision rule

```text
No implementation of T2/T3 until Q1-Q8 and the acceptance criteria are approved.
T1 provider boundary is merged and remains harmless until a real Pi runtime is configured.
SAG2 literature experiment remains paused.
```
