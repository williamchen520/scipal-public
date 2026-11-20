# Audit-First Retrieval for Scientific Evidence: Exposing What Aggregate Recall Hides

> Preprint draft — not submitted. Author/affiliation TODO.
> Evidence boundary: all numbers below are from the current S1 evaluation; no external deployment is claimed.

## Abstract

Retrieval-augmented generation for scientific evidence is commonly evaluated with aggregate retrieval metrics such as recall@k and nDCG@k. These metrics are necessary but insufficient: a system can retrieve a gold sentence for most queries while still omitting a facet, a source version, or a claim–evidence link that a scientist needs in order to audit the answer. We present an audit-first retrieval prototype that records, for each answer, the retrieved sentences, their provenance, retrieval and rerank scores, whether each sentence was cited, and the claim–evidence mapping. On a 50-question internal scientific benchmark (30 development, 20 held-out), the base retriever reaches recall@10 of 0.7333 and 0.8500, respectively. A post-rerank score blend improves mean nDCG@10 by 0.0432 on development and 0.0947 on held-out, but changes only 8 of 20 held-out queries (11 unchanged, 1 worse). A lexical facet audit marks 19 of 50 queries as partially covered and 1 as uncovered; 14 queries have recall@10 at least 0.8 while still missing at least one facet. We also report negative results: a citation-graph prior is near random on the local sparse graph, and a local 7B generator is unreliable for claim grounding. We argue that scientific RAG should report residual error surfaces and auditability, not only aggregate recall.

## 1. Introduction

Scientific answers are not just ranked passages. A usable answer must let a researcher see which sentence supports which claim, where that sentence came from, which version of the source was used, and what was not retrieved. Aggregate recall measures whether a relevant item appears in a ranked list; it does not measure whether the evidence needed for a particular conclusion is present, traceable, and correctly attached to a claim.

This distinction matters for two reasons. First, high recall can coexist with systematic omissions on a subgroup of queries. Second, feedback-driven tuning can improve the mean while degrading individual queries, especially when the evaluation uses a single gold sentence for an open-ended question.

We therefore study three questions:

- **RQ1.** When aggregate recall is already moderate or high, what residual failures remain?
- **RQ2.** Can an evidence ledger expose those failures in a form a researcher can review?
- **RQ3.** Do feedback-style retrieval adjustments and graph priors improve scientific retrieval, or amplify existing bias?

Our contributions are:

1. An audit record that connects claims, cited sentences, source provenance, scores, and configuration versions.
2. A failure analysis separating exposure bias from anchor ambiguity.
3. A set of negative results that are usually omitted from retrieval papers.
4. A reproducible evaluation and artifact boundary for a small, single-corpus study.

We do **not** claim state-of-the-art retrieval, production readiness, or external user adoption.

## 2. Related Work

Retrieval-augmented generation combines a retriever with a generator and is widely used for knowledge-intensive tasks [1]. Scientific retrieval benchmarks such as SciFact and BEIR evaluate evidence retrieval and claim verification [2,3]. Prior work has also shown that generators use evidence unevenly when relevant passages are placed in long contexts [4].

Our focus is different: we treat the evidence record itself as the object of evaluation. Rather than asking only whether the gold sentence was retrieved, we ask whether the system can show what was retrieved, what was cited, what was missing, and how the answer changed.

## 3. System

### 3.1 Evidence ledger

For each answer we store:

```text
answer_id
query
claims[]:
  claim_id
  text
  cited_sentence_ids
evidence[]:
  sentence_id
  paper_id
  paragraph_id
  section
  page
  retrieval_score
  rerank_score
  rank
  cited
  review_priority
config_id
corpus_snapshot_id
scope
```

The ledger is not a ranking log. It is a claim–evidence accounting record. A sentence is marked `cited` only when a claim points to it; a claim with no cited sentence is `uncited`; a claim pointing to a missing sentence is `unknown_evidence`.

### 3.2 Audit loop

The human review loop is:

```text
answer
  -> ledger
  -> researcher inspects evidence
  -> accept / reject / select / add evidence / rewrite
  -> new ledger version
  -> server-side verification
  -> closed or unresolved
```

Every revision receives a new `answer_id` and a `parent_answer_id`; old versions are not overwritten. A close operation requires a revision ledger, a passing structural verification, and a server-computed diff. The client cannot declare closure by setting a boolean.

### 3.3 Failure taxonomy

We use two failure layers:

- **Exposure bias.** Feedback only covers items that were retrieved and shown. Unretrieved evidence never receives feedback.
- **Anchor ambiguity.** Open-ended questions have no unique gold sentence; single-gold ranking metrics can move without a meaningful change in answer quality.

These layers motivate per-query audit rather than aggregate-only evaluation.

## 4. Experimental Setup

### 4.1 Data

S1 contains 50 internal scientific questions. Gold sentence IDs cover 49 of 50 questions in the current corpus. We use 30 development and 20 held-out questions; 18 of the 20 held-out questions have an ID overlap with the current trace set.

### 4.2 Metrics

We report:

```text
Recall@10
nDCG@10
facet coverage status (covered / partial / uncovered)
high-priority evidence count
claim citation coverage
```

Facet coverage is a lexical baseline: query terms are checked against the retrieved sentence text. It is not a semantic decomposition and not a claim–evidence verifier.

### 4.3 Baselines

The base retriever is the production sentence hybrid retriever. The post-rerank candidate blends rerank score with retrieval score using a fixed λ; μ is fixed at zero. The candidate is evaluated offline and is not enabled in the base system.

## 5. Results

### 5.1 Base retrieval is not the only bottleneck

| Split | n | Recall@10 | nDCG@10 |
|---|---:|---:|---:|
| Development | 30 | 0.7333 | 0.5820 |
| Held-out | 20 | 0.8500 | 0.5847 |

The held-out recall is high enough that a recall-only dashboard would look healthy. It does not show which queries still lack a required facet.

### 5.2 A positive mean can hide a small, uneven effect

| Split | nDCG delta | 95% CI | Changed queries |
|---|---:|---|---|
| Development | +0.0432 | [0.0087, 0.0862] | — |
| Held-out | +0.0947 | [0.0241, 0.1683] | 8 improve / 11 unchanged / 1 worse |

The held-out interval does not cross zero, but the effect is concentrated. The worse case moves the gold sentence from rank 3 to rank 5, with a gold lexical score of zero. A mean-only report would hide this regression.

### 5.3 High recall still leaves facet gaps

Across the 50 S1 questions:

```text
mean Recall@10        0.7800
facet covered         30
facet partial         19
facet uncovered        1
high recall + partial 14
```

Fourteen queries have recall@10 at least 0.8 while at least one query facet is not covered by the final anchors. This is the central empirical observation of the paper: aggregate recall and facet completeness are different quantities.

### 5.4 Negative results

**Citation graph prior.** On the local graph (338,581 edges; 20 evaluated papers), the graph prior achieves Recall@10 of 0.0000 and MRR of 0.0246. The local citation graph is sparse and points mostly outside the local corpus. We freeze the method rather than integrate it.

**Local 7B generation.** In a separate QA evaluation, a local 7B model reaches answer coverage of 0.5444 (baseline) and 0.5722 (adaptive), versus 0.9667 for a cloud model on 30 questions; refusal accuracy is 0.25 versus 1.00. On claim-grounding checks, the same local model frequently marks rewritten claims as unsupported. We therefore do not use it as a verifier or as a default generator.

**Citation coverage is not evidence support.** In an audit example, a generated answer has 7 claims, all 7 with citations, but structural verification fails. The ledger must preserve both `citation_coverage` and `verification_ok`; one cannot substitute for the other.

## 6. Discussion

### 6.1 Recall is a monitoring metric, not an audit

A recall of 0.85 means that, on average, the gold sentence is often retrieved. It does not mean that every answer is auditable. The residual 15% is not noise; it is the part a scientist must see.

### 6.2 Why aggregate optimization is unsafe for mixed query types

Anchored queries have a relatively clear evidence target. Open-ended questions may have several valid evidence sentences, and a single-gold metric can penalize a correct but differently phrased answer. A global λ tuned on the mixture can improve the mean while harming a subgroup.

### 6.3 What the audit record adds

The ledger makes the following visible:

```text
which sentence was cited
which sentence was retrieved but not cited
which claim has no citation
which source version was used
which config produced the answer
what changed in the next version
```

This is the minimum for a researcher to reject or repair an answer without reconstructing the retrieval process from scratch.

## 7. Limitations

- S1 has 50 questions and one local corpus.
- Held-out has only 20 questions; 18/20 have ID overlap.
- Facet coverage is lexical and checks final anchors, not all candidates.
- No independent second annotator and no human-labeled anchor taxonomy.
- The λ candidate is offline-only and not integrated into the base retriever.
- The local 7B negative result is from a QA/grounding setting, not a dedicated copy-editing benchmark.
- No external user study or production deployment.

These limitations bound the claims: the paper is an audit-first prototype study, not evidence of general scientific retrieval performance.

## 8. Conclusion

Scientific RAG should report what aggregate recall hides: missing facets, unresolved claims, provenance gaps, and version changes. On a small internal benchmark, the base retriever is already moderate-to-high recall, yet 14 of 50 queries have high recall with incomplete facet coverage. A post-rerank blend improves the mean but affects only a minority of queries and can worsen individual cases. Graph and local-generator experiments are negative. We conclude that recall is necessary but insufficient, and that an evidence ledger with a human review loop is a more appropriate evaluation surface for scientific retrieval.

## Artifact and reproducibility

The artifact contains:

```text
audit ledger schema and synthetic sample
PostgreSQL audit tables
outbox worker
server-side verification and diff
S1 traces and evaluation scripts
negative-results index
```

The artifact is a research preview, not a production service. All manuscript and evidence examples are synthetic or derived from the local corpus; no private manuscript is included.

## References (draft)

1. Lewis et al. Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks. NeurIPS 2020.
2. Wadden et al. Fact or Fiction: Verifying Scientific Claims. EMNLP 2020.
3. Thakur et al. BEIR: A Heterogeneous Benchmark for Zero-shot Evaluation of Information Retrieval Models. NeurIPS 2021.
4. Liu et al. Lost in the Middle: How Language Models Use Long Contexts. TACL 2023.
5. Gao et al. Retrieval-Augmented Generation for Large Language Models: A Survey. arXiv 2023.

> Bibliography formatting, author list, figures, and venue-specific style are TODO.
