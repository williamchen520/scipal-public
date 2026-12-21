# BioAgent Context Design

> Date: 2026-12-21  
> Status: design table, waiting for implementation approval  
> Scope: BioAgent context pack, memory layers, stage budgets, provenance and evolutionary feedback  
> Reuse: BioCase / ToolContract / ToolRelease / CodeRAG / Audit / task trace / ToolInspector memory

## 1. Decision

```text
SciPal owns authoritative context and context governance.
The provider owns only the model-window prompt and internal compression.
Memory is a candidate layer, never an authority substitute.
```

```text
FluxMem      -> experience/memory topology and three-stage refinement
MemEvolve    -> offline context-strategy comparison and evolution
ReasoningBank-> success/failure distillation into candidate skills
A-MEM        -> evidence-note linking (candidate only, no silent rewrite)
Mem0         -> optional conversation/user preference memory only
```

## 2. Layer model

| Layer | SciPal owner | Examples | May influence evidence/approval? |
|---|---|---|---|
| Authority | PostgreSQL + governance services | BioCase, ToolContract, ToolRelease, BioRun, approvals, audit | Yes, authoritative |
| Evidence | RAG / claims / evidence services | literature, tool docs, evidence refs, claims | Yes, with citations |
| Experience | memory service candidate | run episode, inspection episode, incident/repair | No, reference only |
| Skill | candidate procedural memory | candidate playbook, recommended check | No, human approval required |
| Context | context composer | activated subgraph / BioContextPack | No, derived view |
| Evolution | offline evaluation | replay metrics, candidate context policy | No, human approval required |
| Provider | local model / DSH / other | prompt, tool loop, internal context window | No, receives bounded context only |

## 3. Node and edge contract

| Element | Meaning | Required fields |
|---|---|---|
| SemanticNode | Tool docs / literature / claim evidence | source_kind, ref, evidence_id, version, score_kind |
| EpisodicNode | Case task / run / inspection / arbitration episode | case_id or task_id, run_id, status, tool/version, code_digest, timestamps |
| ProceduralNode | Candidate skill / playbook / recommended check | skill_id, status=candidate/approved/rejected, source_episodes, evidence_refs, version |
| GroundEdge | Semantic fact supports a step | src, dst, relation=ground, evidence_ref |
| DistillEdge | Episode produces candidate procedure | src, dst, relation=distill, source_episodes |
| StepLinkEdge | Temporary link inside one task | src, dst, relation=step_link, ephemeral=true |
| FeedbackEdge | Human/validation/incident feedback on an episode | target, cause, outcome, actor, refs |
| StaleEdge | Version invalidates a memory link | target, invalidated_by, version_hash |

Rules:

```text
docs and literature are separate semantic sources; scores are never merged
history cases never enter claim supports/opposes evidence
memory status candidate must stay visibly candidate
approved procedural memory requires a human transition
```

## 4. BioContextPack contract

| Field | Purpose |
|---|---|
| context_id / context_digest | stable identity and audit binding |
| workspace_id / case_id / task_id / run_id | scope and trace keys |
| stage | plan / qc / run / interpret / review / code |
| policy_version | context policy used to assemble the pack |
| data_class / redaction | data boundary and minimization |
| token_budget / tokens_used | bounded provider input |
| nodes / edges | activated local subgraph |
| evidence_refs | retrievable source references |
| versions | case, data, tool release, snapshot, code, policy digests |
| freshness | created_at, valid_until, invalidated_by |
| consumer | local_model / DSH / other provider |

The pack is a **derived view**. Persisted authority remains in BioCase,
ToolContract, ToolRelease, BioRun and Audit.

## 5. Stage context matrix

| Stage | Required context | Optional context | Excluded by default | Budget target |
|---|---|---|---|---|
| plan | objective, assay, organism, data schema, tool contract | literature/tool docs, similar episodes, candidate skills | raw rows, unrelated cases | medium |
| qc | data schema/summary, QC constraints, prior failures | checks, incidents, candidate checks | raw data, unrelated evidence | small |
| run | task graph, tool release, effective/critical parameters, site/sandbox constraints | prior run outcomes, incident patterns | raw data, speculative context | medium |
| interpret | run metrics, artifacts, approved evidence, claims, failures | similar episodes, tool docs | raw data, unapproved claims | large |
| review | decisions, approvals, audit refs, risk, evidence refs | precedents, candidate playbooks | raw data, unreviewed evidence | medium |
| code | package profile/graph, bounded code context, repo map, gate/tests | prior code episodes, plan/compatibility | whole package, secrets, raw data | small |

Each stage uses deterministic priority, not model-by-model ad hoc selection.

## 6. Evolution loop

```text
Stage I  assemble activated subgraph
  semantic retrieval + episodic retrieval + procedural inheritance

Stage II refine after feedback
  human reject / validation fail / incident
  -> link expansion, link pruning, granularity adjustment
  -> bounded rounds, no authority writes

Stage III offline consolidation
  cluster successful episodes
  -> candidate procedural skills
  -> replay on historical cases with domain metrics
  -> human review before activation
```

MemEvolve is used **offline** to compare context strategies:

```text
encode / store / retrieve / manage policy candidates
-> replay metrics: success, evidence coverage, parameter correctness,
   token/latency cost, manual review time
-> human approval
-> update context policy version
```

## 7. Existing SciPal anchors

| Existing component | Context role |
|---|---|
| `services/runtime/bio_cases.py` | case context / task graph / runs / evidence |
| `services/runtime/tool_inspector.py` | tool inspection semantic/episodic/procedural memory |
| `services/runtime/tool_inspection_memory.py` | persisted inspection episodes and candidate skills |
| `services/runtime/parameter_memory.py` | parameter history and expiry |
| `code_rag/context.py` | bounded code context package |
| `code_rag/repomap.py` | repository map token budget |
| `services/scheduler/task_trace.py` | task-level reconstruction |
| `services/observability/tracing.py` | route/service/db parent span chain |
| `services/governance/audit.py` | audit authority and decision chain |

## 8. Implementation plan

| ID | Work item | Output | Acceptance | Priority | Status |
|---|---|---|---|---|---|
| C0 | BioContextPack contract | schema + validation tests + fixtures | one pack validates all required IDs/refs/budget | P0 | DONE |
| C1 | Context adapters | readers for case/data/tool/evidence/run/audit | pack assembled from real services, no raw data | P0 | DONE |
| C2 | Stage policies and budgets | plan/qc/run/interpret/review/code policies | deterministic selection, token cap, redaction tests | P0 | DONE |
| C3 | Context digest and audit | context_digest on context use | audit event can reference pack and evidence | P0 | DONE |
| C4 | Provider handoff | same pack to local model/DSH/other | provider cannot bypass tools or read authority DB | P1 | DONE |
| C5 | Stage II feedback refinement | feedback edges + bounded link edits | human/validation/incident feedback updates candidate memory only | P1 | DONE |
| C6 | Stage III offline evolution | episode clustering + replay metrics | candidate playbook and context strategy need human approval | P2 | DONE |

## 9. Non-goals / red lines

```text
no raw patient data or raw rows to external providers
no model-owned authority state
no automatic approval, claim, ToolContract or arbitration mutation
no merged docs/literature retrieval scores
no silent rewriting of evidence or old memories
no MemEvolve/FluxMem runtime dependency required
no provider-specific context logic in SciPal services
```

## 10. References

- [MemEvolve](https://arxiv.org/html/2512.18746)
- [FluxMem](https://arxiv.org/html/2605.28773v1)
- [ReasoningBank](https://arxiv.org/abs/2509.25140)
- [A-MEM](https://arxiv.org/abs/2502.12110)
- [Mem0](https://arxiv.org/abs/2504.19413)
- [Local FluxMem plan](2026-12-16-fluxmem-inspector-arbitration-plan.md)

## 11. C0 evidence

```text
services/runtime/bio_context.py
  BioContextPack builder
  STAGES / LAYERS / EDGE_RELATIONS validation
  tokens_used <= token_budget
  canonical context_digest
tests/test_bio_context.py: 3 tests, OK
```

## 12. C1 evidence

```text
services/runtime/bio_context_adapters.py
  BioContextAssembler reads BioCaseRegistry / ToolInspectionMemoryStore
  projects IDs/statuses/versions/evidence/audit refs only
  excludes raw payloads and case context_json
tests/test_bio_context_adapters.py: 2 tests, OK
```

## 13. C2 evidence

```text
services/runtime/bio_context_policies.py
  STAGE_POLICIES for plan/qc/run/interpret/review/code
  deterministic type priority + node_id ordering
  token budget cap
  raw/rows/records/samples/payload/content/patients redaction
tests/test_bio_context_policies.py: 3 tests, OK
```

## 14. C3 evidence

```text
services/governance/bio_context_audit.py
  action=bio.context.used
  object_digest=context_digest
  metadata includes context_id/stage/case/token counts
  evidence_refs preserved
tests/test_bio_context_audit.py: 3 tests, OK
```

## 15. C4 evidence

```text
services/agents/bio_context_handoff.py
  provider_handoff(): authority_access=false, tool_gateway_required=true
  same bounded context for local_model / dsh / tool_gateway
services/agents/bio_code.py
  CodeAuthoringRequest context_pack injection into provider prompt
  CodeRepairRequest preserves context_pack
tests/test_bio_context_handoff.py: 4 tests, OK
```

## 16. C5 evidence

```text
services/runtime/bio_context_feedback.py
  refine_context_pack()
  human_acceptance / human_rejection / validation_failure / incident
  adds feedback_event node and feedback edge
  mutates candidate procedural skill only
  approved/semantic nodes unchanged
  max 2 rounds and one link per feedback
tests/test_bio_context_feedback.py: 3 tests, OK
```

## 17. C6 evidence

```text
services/runtime/bio_context_evolution.py
  cluster_episodes() -> candidate playbook, requires_human_approval=true
  replay_context_policy() -> valid_rate / token / evidence / type coverage
  no authority writes and no auto activation
tests/test_bio_context_evolution.py: 2 tests, OK
```
