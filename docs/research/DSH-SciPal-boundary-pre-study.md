# DSH × SciPal Boundary Pre-Research Report

> Status: pre-research, not an implementation commitment.
> Date: 2026-11-21.
> Scope: single-user, public-network, code-heavy phase.
> Purpose: separate orchestration from domain execution and evidence authority.

## 0. Executive summary

Current decision:

```text
DSH        = orchestrator, general brain, engineering crew
SciPal     = domain backend: RAG, code execution, task/evidence/arbitration
Scheduler  = not built now
Research mode = deferred
Arbitration = keep dormant, preserve schema and IDs
```

The two systems are complementary, not a master/slave pair:

```text
DSH decides what to do and how to interact.
SciPal decides what is true in the corpus and what evidence exists.
```

The boundary must survive even while the research mode is dormant.

## 1. Context

Current phase:

```text
single user
public network available
data-out-of-network is not a hard requirement
projects are code-heavy
literature-agent workflows exist but are secondary
```

Therefore the immediate goal is engineering throughput, not full research
governance.

At the same time, SciPal already contains research assets:

```text
claims
claim_cards
claim_evidence
adjudications
rag_adjudications
review_projects
screening_decisions
risk_of_bias
conflict flags
PRISMA / kappa
```

These are not disposable. They are a dormant governance layer.

## 2. Roles

| Capability | DSH | SciPal |
|---|---|---|
| task decomposition | primary | not responsible |
| conversational interaction | primary | API only |
| tool selection | primary | tool provider |
| literature RAG | caller | executor |
| code RAG | caller | executor / sandbox |
| code edit / git | primary | not responsible |
| evidence binding | passes run_id | authority |
| claim adjudication | initiates | authority |
| engineering approvals (SDD) | participates | records |
| research approvals | orchestrates | arbitration authority |

## 3. Two modes

### Engineering mode

```text
goal: change the system
tools: shell, git, filesystem, tests, database debug
output: diff, tests, PR, artifact
approval: SDD / Rule 11 / Rule 12 / Rule 13
```

Direct database or filesystem inspection is allowed here.
Its results are labeled:

```text
engineering_debug
```

They are not research evidence.

### Research mode

```text
goal: produce an auditable claim
tools: literature RAG, code RAG, evidence APIs
output: claim + evidence_id + run_id + snapshot
approval: human adjudication
```

Direct database fallback is allowed only if explicitly labeled:

```text
rag_unavailable / direct_db_fallback
```

It must not be presented as RAG output.

## 4. Core boundary

### 4.1 DSH is not the evidence authority

DSH may choose:

```text
what to search
which tool to call
how to synthesize
```

DSH may not decide:

```text
what counts as evidence
which claim is accepted
```

Those belong to SciPal.

### 4.2 Direct lookup is allowed for debugging, not for disguised research

```text
development / troubleshooting -> direct DB is fine
research task -> call RAG, record run_id, use returned evidence
RAG failure -> report blocked or label fallback
```

### 4.3 Evidence labels

```text
rag_evidence          eligible for claims
direct_db_fallback    not eligible without review
engineering_debug     never eligible
```

### 4.4 Mode isolation

```text
research mode cannot call shell / arbitrary DB
engineering mode cannot write claim_evidence
mode switch requires an explicit human action
```

## 5. Architecture options

### Option A — DSH as orchestrator (current recommendation)

```text
DSH
  -> SciPal RAG APIs
  -> SciPal task / evidence APIs
  -> SciPal sandbox for code execution
```

Advantages:

```text
no scheduler to build
leverages DSH planning, retries, interaction
single-user fit
fast iteration
```

Costs:

```text
DSH is a single point of failure
session state is not a durable research record
requires discipline to keep modes separate
```

### Option B — SciPal fallback-lite

A narrow, server-side workflow engine:

```text
task spec
  -> retrieve
  -> evidence
  -> claim draft
  -> human adjudication
  -> report
```

Fixed DAG, limited tools, no shell, no code edit.

Advantages:

```text
runs without DSH
reproducible
evidence-bound
multi-user ready
```

Costs:

```text
another runtime
another tool registry
another failure surface
```

### Option C — Full DSH clone

Rebuild planner, tool loop, context management, plugin system, IDE.

Not recommended:

```text
duplicated maintenance
two drifting brains
large security surface
no current requirement
```

## 6. Scheduler question

For one user, a full scheduler is over-engineering.

Minimum viable execution:

```text
task table
one worker
status: queued / running / waiting_human / completed / failed
retry / cancel / timeout
```

This is an executor, not a scheduler.

Code execution must not run in the web process:

```text
container / sandbox
CPU / memory / time limits
no secrets
no arbitrary network
artifacts persisted
```

## 7. Research mode and arbitration

The arbitration layer is already substantial. Keep it dormant, not deleted.

When activated, it should own:

```text
claim acceptance
evidence sufficiency
conflict resolution
reviewer decisions
stale-evidence detection
```

Activation triggers:

```text
private or clinical data
publication-grade claims
external users
multi-user collaboration
audit / regulatory requirement
data cannot leave the network
```

Until then:

```text
do not write engineering debug data into claim tables
do not fork a second arbitration schema
keep task_id / run_id / snapshot_id stable
```

## 8. Data and network posture

Current:

```text
public network allowed
public code and literature
no patient data
```

Even in this phase, label:

```text
public
private
license-restricted
```

Future data-residency requirements should not require a schema rewrite.

## 9. Risks

| Risk | Impact | Mitigation |
|---|---|---|
| DSH bypasses RAG and claims it used RAG | fake evidence | mode contract + labels |
| engineering data pollutes claim_evidence | corrupt research layer | separate tables / labels |
| DSH is down | no orchestration | fallback-lite when required |
| generated code runs in web process | security incident | sandbox worker |
| two orchestrators drift | inconsistent behavior | one primary, one narrow fallback |
| over-building scheduler | wasted effort | defer until multi-user |
| stale evidence after index change | wrong claims | snapshot/version binding |

## 10. Decision gates

| Trigger | Action |
|---|---|
| still single user, public data | keep Option A |
| DSH unavailable blocks work | start fallback-lite |
| multi-user / scheduled tasks | add queue and worker |
| private / clinical data | activate research mode |
| publication / external claims | activate arbitration |
| code execution incidents | harden sandbox before scaling |

## 11. Roadmap

### Phase 0 — current

```text
DSH orchestrator
SciPal RAG + evidence backend
no scheduler
no research mode
```

### Phase 1 — contract hardening

```text
task_id / run_id / evidence_id / snapshot_id
research vs engineering labels
code task provenance: repo, commit, env, command, artifact
```

### Phase 2 — fallback-lite

```text
one fixed literature workflow
one code-RAG workflow
durable task table + single worker
```

### Phase 3 — research mode

```text
activate claims / adjudication
bind evidence to snapshots
stale detection
```

### Phase 4 — multi-user

```text
queue
priority
tenant scope
quota
```

## 12. Open questions

```text
1. Which DSH session state must become a durable SciPal task record?
2. What is the minimum evidence object for a code-RAG result?
3. Should code execution live in SciPal or a separate sandbox service?
4. Which claims require dual review vs single adjudication?
5. How long must old snapshots remain reproducible?
6. What is the exact boundary between engineering_debug and rag_evidence?
```

## 13. Recommendation

```text
Keep DSH as the single-user orchestrator.
Keep SciPal as the domain execution and evidence authority.
Do not build a scheduler yet.
Do not activate research mode yet.
Preserve the arbitration layer and its IDs.
Add only the cheap provenance needed to reconnect later.
```

Bottom line:

```text
DSH can be the brain and the engineering crew,
but SciPal must remain the authority for corpus evidence.
The two roles can share a user session,
but they must not share the definition of evidence.
```
