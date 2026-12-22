# SAG2 Literature RAG Supplement Plan

> Date: 2026-12-22  
> Status: COMPLETE; L0-L5 DONE, L6 DONE — keep experiment, defer production integration  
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
| L1.1 | Select source query pool | candidate pool from existing `eval/gold/` literature questions | source IDs and paper/paragraph refs retained | P0 | DONE |
| L1.2 | Curate multi-hop queries | reviewed query file with expected evidence IDs | 50-100 queries across single-hop/multi-hop/negative | P0 | DONE |
| L2.1 | Lexical baseline | PostgreSQL FTS literature baseline report | Recall@10, nDCG@10, MRR recorded | P0 | DONE |
| L2.2 | Hybrid baseline | current vector/hybrid literature report | same metrics, recorded | P0 | DONE |
| L3.1 | Expansion core | pure SAG2-style candidate expansion module | deterministic 1-hop and 2-hop runs | P0 | DONE |
| L3.2 | Literature adapter | adapter to existing literature evidence schema | paper/paragraph/evidence provenance preserved | P0 | DONE |
| L3.3 | Retrieval integration | disabled-by-default `hybrid_sag2` path | no production default; compare against baseline | P1 | DONE |
| L4 | Decision model ablation | local-model vs no-model comparison | quality, call count, latency, token estimate reported | P1 | DONE (pilot) |
| L5 | Bio entity/provenance validation | alias/ambiguous entity and citation checks | no provenance loss; guard tests | P1 | DONE |
| L6 | Go/no-go report | recommendation: defer, keep experiment, or integrate | human approval before any production change | P1 | DONE |

### 7.1 Existing assets and boundaries

| Asset | Role in experiment |
|---|---|
| `eval/gold/seed_100.jsonl` | existing reviewed literature questions and evidence IDs |
| `eval/gold/seed_auto.jsonl` | candidate questions for missing categories; must be reviewed |
| `services/search/hybrid_search.py` | current vector/BM25/hybrid retrieval surface |
| `services/search/pg_fts.py` | PostgreSQL lexical retrieval surface |
| `services/search/pg_paragraph_retriever.py` | paragraph-level evidence retrieval |
| `services/guard` / scipal-guard | entity alias and ambiguity checks |
| `BioContextPack` / evidence refs | downstream provenance requirements |

### 7.2 Execution guardrails

```text
L1 query labels must be human-reviewed before L2 scores are trusted
L2/L3/L4 must keep the same gold set and same candidate budget
1-hop and 2-hop runs must be reported separately
decision-model calls must be ablatable
no production default until L6 human approval
no docs/literature score merging
no raw/restricted data sent to external models
```

### 7.3 L1.1 evidence

```text
scripts/build_sag2_literature_pool.py
eval/gold/sag2_literature_pool.jsonl
eval/gold/sag2_literature_pool.summary.json

queries: 100
curated: 31
auto_candidate: 69
multi_hop: 4
no_answer: 4
single_hop: 23
```

### 7.4 L1.2 evidence

```text
scripts/build_sag2_literature_pool.py --source eval/gold/seed.jsonl
                                     --source eval/gold/regression_20.jsonl
eval/gold/sag2_literature_reviewed.jsonl
eval/gold/sag2_literature_reviewed.summary.json

queries: 50
review_status: curated 50
single_hop: 42
multi_hop: 4
no_answer: 4
```

The reviewed pilot set reaches 50 queries. The multi-hop subset is still only
4 queries; L2 scores should report that subset separately rather than treating
it as evidence of general multi-hop superiority.

### 7.5 L2 evidence

```text
eval/gold/sag2_literature_compatible.jsonl
  legacy -> current corpus mapping
  80 compatible rows / 76 answerable rows / 4 refusal rows

eval/results/sag2_baseline_fts.json
  PostgreSQL FTS: Recall@10 0.1316, MRR 0.1250, nDCG@10 0.1267
eval/results/sag2_baseline_hybrid.json
  current hybrid: Recall@10 0.5592, MRR 0.4213, nDCG@10 0.4498
  refusal accuracy 0.0

docs/ops/SAG2-Literature-Baseline-2026-12-22.md
```

Caveat: the L1.2 reviewed 50-query set uses legacy corpus IDs and is not
compatible with `scipal_rebuild`. L2 ran on the provisional compatible mapping
(14 legacy-curated + 66 auto-candidate queries, only 1 multi-hop query). This
is enough to establish a baseline gap, not enough to make a SAG2 production
decision. L3 must preserve the same set and L6 must re-check the gold set.

### 7.6 L3.1 evidence

```text
services/search/sag2_expansion.py
  Sag2Config / Sag2Candidate / Sag2Result
  bounded 1-hop and 2-hop expansion
  protected top-F candidates
  activated terms and expanded-from provenance
  optional score_fn decision boundary
tests/test_sag2_expansion.py: 3 tests, OK
```

### 7.7 L3.2 evidence

```text
services/search/sag2_literature_adapter.py
  candidate_from_evidence()
  evidence_from_candidate()
  expand_literature()
  preserves paper_id / para_id / sentence_ids / section_path
  adds sag2 round / expanded_from / activated_terms provenance
tests/test_sag2_literature_adapter.py: 2 tests, OK
```

### 7.8 L3.3 evidence

```text
services/search/sag2_hybrid.py
  SCIPAL_SAG2_LITERATURE_MODE flag
  HybridSag2Retriever
  disabled path calls base search only
  enabled path returns backend=hybrid_sag2
tests/test_sag2_hybrid.py: 3 tests, OK

The production route is unchanged; this is an opt-in experimental composition.
Actual 1-hop/2-hop comparison against the L2 baselines still needs an
experiment runner.
```

### 7.9 L3.3 comparison runner evidence

```text
eval/sag2_compare.py
  compares hybrid baseline / 1-hop / 2-hop on the compatible gold set
  uses the running local literature API through authenticated HTTP

eval/results/sag2_compare_pilot.json
  pilot on the first 3 compatible queries:
  baseline recall@10 0.3333
  1-hop recall@10 0.3333
  2-hop recall@10 0.3333
```

The 3-query pilot shows no difference; it is only a runner smoke result. A
larger run is still required before interpreting expansion quality.

### 7.10 L4 pilot evidence

```text
services/search/sag2_decision.py
  LocalLLMDecisionModel through ModelGateway
  candidate-text scores constrained to candidate IDs

eval/results/sag2_compare_decision_pilot.json
eval/results/sag2_compare_no_decision_pilot.json

first 2 compatible queries:
  baseline recall@10 0.5
  1-hop recall@10 0.5
  2-hop recall@10 0.5
  with decision model: 6 calls (1-hop), 8 calls (2-hop)
  without decision model: same recall
```

The pilot shows no quality gain and no latency/token accounting. It is a
decision-model ablation smoke result, not evidence for or against SAG2.

### 7.11 L5 evidence

```text
services/search/sag2_provenance.py
  validate_sag2_evidence()
  paper_id / para_id / source_kind checks
  sentence citation ownership checks
  sag2 round / expanded_from / activated_terms checks
  optional guard_fn ambiguous / unknown_ratio checks
tests/test_sag2_provenance.py: 4 tests, OK
```

### 7.12 L6 go/no-go

```text
docs/ops/SAG2-Literature-GoNoGo-2026-12-22.md
decision: keep experiment, defer production integration
production default: no
experiment flag: SCIPAL_SAG2_LITERATURE_MODE (default off)

The decision is based on the L2 baseline no-gain pilots, the mostly
auto-candidate compatible set, and the missing latency/token accounting.
```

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
