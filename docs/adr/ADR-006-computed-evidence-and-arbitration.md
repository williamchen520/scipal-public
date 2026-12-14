# ADR-006: Computed evidence and generic arbitration subjects

- Date: 2026-12-14
- Status: proposed
- Related: `docs/architecture/Bio-Agent-Integration-Proposal-v0.1.md`,
  `docs/architecture/Arbitration-Independence.md`,
  `docs/architecture/Agent-Contracts-Design.md`
- Scope: contract only; no implementation in this ADR

## Context

SciPal's evidence and arbitration layers were built around literature claims.
Three concrete assumptions now block bio/computational evidence:

1. `EvidenceRef.from_tree()` accepts only `literature` and `code`
   (`services/evidence/ref.py:43`). The agent contract already allows
   `computed` in `services/agents/contracts.py`, so the public contract and the
   evidence model disagree.
2. `claim_card_evidence.paper_id` is `NOT NULL`
   (`deploy/sql/scipal_core_schema.sql:113`). A computed result has a
   `run_id` + `artifact_id`, not a paper id. Faking a paper id would corrupt the
   evidence lineage.
3. The arbitration core is independent, but its service and API are still
   claim-oriented: `ArbitrationService.evaluate_claim()`,
   `transition_claim()`, and `routes/arbitration.py` only operate on claim
   tickets. The contracts already allow `subject_type = run | artifact`; the
   product surface has not caught up.
4. `ArbitrationFeedback` exists for parameter adjustment, but the feedback
   router is in-memory (`services/agents/feedback.py:26`). It is not durable and
   not a source of truth.

The Bio-Agent proposal already identified the direction. This ADR freezes the
contract before code starts, so bio does not create a second evidence table or
a second arbitration engine.

## Decision

### 1. Extend one evidence reference, do not add a second evidence store

`EvidenceRef` becomes a discriminated union:

```text
literature
  document_id = paper_id
  node_id     = sentence/node id
  anchor      = char_start / char_end

code
  document_id = repository/file id
  node_id     = symbol/unit id
  anchor      = file_path / line_start / line_end

computed
  document_id = artifact_id
  node_id     = metric name or artifact locator
  anchor      = run_id / artifact_id / metric / value / threshold,
                plus optional unit, comparator, method, locator
```

Rules:

```text
1. computed requires run_id + artifact_id + metric + value
2. computed does not require char anchor
3. literature keeps char anchor
4. code keeps file/line anchor
5. EvidenceRef.from_tree() and to_tree() round-trip all three kinds
6. an evidence ref never carries a secret or raw dataset payload
```

`claim_card_evidence` is extended additively:

```text
paper_id          nullable
source_type       literature | code | computed
computed_json     JSONB nullable
node_type         computed uses "metric"
node_id           computed uses metric name
quote             computed may store a formatted metric/value
```

A computed row remains attached to a claim; it is not a standalone truth. The
human creates/accepts the claim after reviewing the computed evidence. We do
not add a second evidence table.

### 2. Computed evidence envelope

```json
{
  "source_kind": "computed",
  "document_id": "artifact_abc123",
  "node_id": "mapping_rate",
  "anchor": {
    "run_id": "run_abc123",
    "artifact_id": "artifact_abc123",
    "metric": "mapping_rate",
    "value": 0.91,
    "threshold": 0.60,
    "unit": "ratio",
    "comparator": "gte",
    "method": "star_solo",
    "locator": "multiqc_general_stats.txt"
  },
  "derived_from": [
    "dataset:ds_001",
    "code:rnaseq@3.28.0",
    "image:sha256:..."
  ],
  "tree_hash": "sha256:..."
}
```

`derived_from` and `tree_hash` are optional in the first migration, but
required for a bio artifact once the artifact manifest is available.

### 3. Generic arbitration subject

`ArbitrationSubject.subject_type` is extended from `claim | run | artifact` to:

```text
claim
run
artifact
parameter_set
```

Each gate is a case on its subject:

```text
parameter_set  -> parameter admission
run            -> execution confirmation
artifact       -> result acceptance
claim          -> claim evidence arbitration
```

The existing `ArbitrationCase` / `EvidencePosition` / `ArbitrationDecision`
state machine is reused. No bio-specific arbitration table and no second state
machine are added. `policy_id` or a future `decision_kind` distinguishes the
gate; the initial implementation may encode it in `policy_id`:

```text
bio.parameter_admission
bio.execution_confirmation
bio.result_acceptance
```

### 4. Generic service and HTTP surface

`ArbitrationService` exposes generic operations:

```text
ensure_case(subject, positions, policy, actor, reason)
evaluate_subject(subject, positions)
transition_case(case_id, action, actor, reason)
list_cases(subject_type, subject_id)
get_case(case_id)
```

The existing claim methods become thin compatibility wrappers:

```text
evaluate_claim(...)
ensure_claim_case(...)
transition_claim(...)
```

The HTTP layer adds generic routes:

```text
GET  /api/arbitration/cases
POST /api/arbitration/cases
GET  /api/arbitration/cases/<case_id>
POST /api/arbitration/cases/<case_id>/action
```

Legacy `/api/arbitration/tickets/<claim_id>` routes remain readable during
migration. They must not be the write path for new bio cases.

### 5. Parameter feedback is durable

`ArbitrationFeedback` is the parameter-level feedback object. It must be
persisted before it can be routed to an agent:

```text
feedback_id
case_id
target_agent_id
target_step
parameter
current_value
suggested_value
bounds
reason
evidence_refs
requires_human
status        pending | applied | rejected | superseded
created_by / created_at / applied_at
```

`FeedbackRouter` may remain as a handler lookup, but it is not the source of
truth. A restart or a different worker must be able to retrieve pending
feedback by `feedback_id`.

### 6. ID and audit linkage

Every computed/parameter/result path carries:

```text
workspace_id
experiment_id
run_id
artifact_id
parameter_set_id / parameter_version
code_version / image_digest
arbitration_case_id
claim_id (only if the evidence is attached to a claim)
```

The audit event records the actor, decision, policy, and before/after state.
The arbitration engine must not import claims, review, code RAG, bio plugins,
or the execution runner.

## Why

- Computed evidence is a first-class source, not a fake paper citation.
- One claim can show literature, code, and computed evidence together.
- Parameter, execution, and result decisions belong to one arbitration chain.
- A durable feedback record lets a bio run pause, receive a parameter change,
  and resume with an auditable diff.
- Keeping arbitration independent prevents a bio-specific fork of the decision
  model.

## Consequences

- `claim_card_evidence.paper_id` becomes nullable; existing readers and tests
  must handle `NULL` without treating it as missing literature.
- `computed_json` needs a backfill default of `NULL`; existing rows are
  unchanged.
- `EvidenceRef.from_tree()` must accept `computed`; the agent contract already
  does, so this closes an inconsistency.
- Generic arbitration routes expand the API surface; the old claim ticket view
  stays as compatibility.
- Feedback persistence adds a table or an event projection; the choice should
  be made in the implementation ADR, not by introducing a second JSON store.
- A computed result still requires a human claim decision; it is never
  automatically accepted.

## Rejected alternatives

```text
Fake paper_id for computed evidence
  rejected: corrupts literature provenance and anchor checks

Create a second computed_evidence table
  rejected: duplicates claim/evidence and forces a second join path

Create bio-specific arbitration
  rejected: duplicates decision state and breaks the independent arbitration
  contract

Store parameter feedback only in memory
  rejected: restart loses approval/feedback; workers cannot coordinate

Treat agent output as a claim automatically
  rejected: violates HITL and candidate-to-claim promotion rules
```

## Open questions

```text
1. Does a computed evidence row require a claim at creation time, or only when
   it enters the formal claim? v1 keeps the attachment explicit.
2. Should `decision_kind` be a field on ArbitrationPolicy or encoded in
   policy_id? v1 may use policy_id; the field can be added without changing
   the state machine.
3. How are parameter version hashes computed: canonical JSON + sorted keys?
4. Which artifact metadata is mandatory before a computed evidence row is
   accepted: sha256 + media_type + run_id + tool version?
5. Are `run` and `artifact` cases independent, or should one run case carry
   three phases? v1 proposes separate cases linked by run_id.
```

## Definition of done

```text
EvidenceRef computed round-trip tests
claim_card_evidence accepts computed rows without paper_id
existing literature/code evidence unchanged
generic arbitration service and HTTP routes pass
parameter feedback survives process restart
one claim can show literature + code + computed evidence
no bio-specific arbitration table or evidence table exists
```
