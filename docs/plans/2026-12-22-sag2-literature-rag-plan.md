# SAG2 Literature RAG Supplement Plan

> Date: 2026-12-22  
> Status: planning, waiting for approval  
> Scope: evaluate SAG2-style lexical multi-hop expansion as a supplemental literature retrieval channel  
> Decision: borrow the algorithm, not SQLite/Jev dependencies; no production default before offline evidence

## 1. Goal

Determine whether SAG2-style query-time lexical expansion improves literature RAG on SciPal's scientific queries, especially:

```text
multi-hop relationship queries
entity-bridge queries
method -> result / dataset -> study queries
exact gene / protein / drug / disease symbol queries
```

SAG2 is a supplement. It does not replace BM25, vector or hybrid retrieval, and it does not decide evidence truth.

## 2. Non-goals

```text
no production default change
no new HTTP route
no SQLite FTS5 index
no Jev or external decision-model dependency
no docs/literature score merging
no raw patient data or restricted passages
no automatic claim/evidence approval
no change to BioContextPack authority boundaries
```

## 3. Placement

```text
Literature RAG
  query
    -> existing BM25 / vector / hybrid candidate pool
    -> optional SAG2-style bounded expansion
         -> decision model scores candidates in shared context
         -> activate terms from top seeds
         -> retrieve unvisited literature passages
         -> repeat at most H rounds
         -> final rescoring
    -> evidence normalization
    -> citation verifier / guard
    -> evidence cards
```

Only literature passages participate in the first experiment. Tool docs remain a separate corpus and score channel.

## 4. SAG2 mechanism to borrow

| Mechanism | Decision |
|---|---|
| BM25 initial candidate pool | reuse |
| Query-time local term expansion | borrow |
| Seed weighting from decision scores | borrow |
| Shared context of selected evidence | borrow, bounded |
| At most 2 expansion rounds | borrow as a configurable cap |
| Final rescoring of old + new candidates | borrow |
| SQLite FTS5 storage | do not borrow |
| Jev-specific dependency | do not borrow |
| Index-time LLM graph extraction | not needed |
| Index-time embeddings | not needed for this channel |

Suggested initial parameters, to be tuned only after the baseline is measured:

```text
initial candidate pool B = 100
protected top F = 5
expansion seeds K = 10
activated terms L = 20
expansion rounds H = 2
final candidates B = 100
```

## 5. Scientific and provenance constraints

```text
paper_id / DOI / PMCID
section
paragraph_id / sentence_id / chunk_id
source_kind = literature
evidence_id
retrieval_round
decision score and decision backend
expanded-from seed and activated term
```

Rules:

```text
exact symbol matches are protected from expansion
ambiguous gene/protein aliases are marked, not silently merged
docs and literature scores stay separate
expanded candidates remain unverified evidence candidates
no restricted passage may be sent to an external decision model
```

Use `scipal-guard` entity vocabulary and existing literature metadata where available.

## 6. Experiment design

### Corpora

```text
corpus A: literature paragraphs / PMC full-text paragraphs
corpus B: tool docs, evaluated separately
```

### Query set

Target 50-100 literature queries:

```text
single-hop fact
multi-hop relation
entity bridge
method -> result
dataset -> study
negative / no-answer
```

Each query carries expected evidence IDs or a reviewed no-answer label.

### Systems

```text
A  BM25 only
B  current vector / hybrid
C  hybrid + SAG2 1-hop
D  hybrid + SAG2 2-hop
E  hybrid + SAG2 without decision model (ablation)
```

### Metrics

| Metric | Purpose |
|---|---|
| Recall@10 | Did the needed passage enter the candidate pool? |
| nDCG@10 / MRR | Ranking quality |
| Evidence precision | How many returned candidates are relevant? |
| Citation validity | Can every claim link back to a valid source? |
| Latency p95 | Practical retrieval cost |
| Decision model calls | Cost of scoring |
| No-answer rate | Avoid forcing an answer when evidence is absent |
| Single-hop regression | Must not damage simple queries |

### Gates

```text
single-hop Recall@10 must not materially regress
multi-hop Recall@10 must improve
citation validity remains 100% on returned evidence
no score merging across source kinds
no raw/restricted data sent to external providers
latency and decision-model cost reported before production decision
```

## 7. Work plan

| ID | Work item | Output | Acceptance | Priority | Status |
|---|---|---|---|---|---|
| L0 | Freeze this plan | plan table + boundaries | approved scope and metrics | P0 | DONE |
| L1 | Build literature evaluation set | reviewed multi-hop query set with evidence IDs | at least 50 queries with labels | P0 | TODO |
| L2 | Baseline retrieval | BM25 / hybrid baseline report | Recall@10, nDCG@10, latency recorded | P0 | TODO |
| L3 | SAG2-style expansion prototype | isolated retrieval module, no production default | 1-hop and 2-hop runs complete | P0 | TODO |
| L4 | Decision model ablation | local-model vs no-model comparison | cost and quality reported | P1 | TODO |
| L5 | Bio entity/provenance validation | alias/ambiguous entity and citation checks | no provenance loss; guard tests | P1 | TODO |
| L6 | Go/no-go report | recommendation: defer, keep experiment, or integrate | human approval before any production change | P1 | TODO |

## 8. Implementation boundary if L6 passes

If the experiment passes, the first production step is behind a disabled-by-default retrieval mode:

```text
retrieval_mode = hybrid | hybrid_sag2
```

Before any such change:

```text
provider handoff and tool gateway boundaries reviewed
C3 audit event can record expansion evidence refs
C2 stage budget includes retrieval expansion cost
human approval recorded
```

## 9. References

- [SAG2: Embedding-Free Multi-Hop Retrieval with BM25 and Decision Models](https://arxiv.org/html/2610.22588)
- [SAG-Wiki](https://github.com/Zleap-AI/SAG-Wiki)
- [SAG-Benchmark](https://github.com/Zleap-AI/SAG-Benchmark)
