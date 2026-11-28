# S7 / S8 Activation Decision

> Date: 2026-11-23
> Status: DECIDED — keep both DEFERRED.
> Scope: S7 Hypothesis Manager, S8 Ontology Aligner.

## 1. Decision

```text
S7 Hypothesis Manager   DEFERRED
S8 Ontology Aligner     DEFERRED
```

这不是“不需要”，而是“当前不满足启用条件”。

## 2. Evidence at decision time

### S7

```text
no hypotheses table
no hypothesis_versions
no hypothesis_evidence
no hypothesis status workflow
10 claims currently exist
0 usable claims after stale-anchor exclusion
single-user workspace
research mode not active
```

### S8

```text
no GO / MeSH / NCBI Gene mapping tables
no candidate-mapping service
no human confirmation workflow
no evidence of entity-alias conflicts driving false contradictions
```

### Operating context

```text
single user
public/networked corpus
engineering-heavy workflow
no private or clinical data
no publication-grade claim yet
```

## 3. Why not now

### S7 premature

```text
hypothesis model without valid evidence becomes an empty form
current 10 claims are all excluded from aggregation
version/status workflow needs real research use to stabilize
DSH side-check display depends on a real evidence chain
```

### S8 premature

```text
ontology alignment is high-cost and domain-specific
GO/MeSH/NCBI licensing and update cadence need a decision
without observed alias conflicts, we would be guessing at the mapping rules
auto-merge of entities is explicitly forbidden
```

## 4. Activation triggers

### S7 trigger — any two of

```text
[ ] research mode is active for real work
[ ] at least 20 human-created hypotheses exist
[ ] at least 10 claims have resolvable, non-stale anchors
[ ] a second researcher needs to review hypotheses
[ ] DSH side-check needs a hypothesis panel
```

### S8 trigger — all of

```text
[ ] biology/medicine is the active domain
[ ] alias/ontology conflicts are observed in real evidence
[ ] an external ontology source and license are chosen
[ ] a human reviewer is available for ambiguous mappings
[ ] candidate mapping can be shown without auto-merge
```

## 5. Prerequisites if activated

### S7 minimum

```text
hypotheses
hypothesis_versions
hypothesis_evidence
hypothesis_status

human creates hypothesis
system attaches evidence
system never auto-accepts
DSH side-check displayed separately
```

### S8 minimum

```text
external GO / MeSH / NCBI Gene adapter
candidate mapping cache
confidence + provenance
human confirm / reject
no forced entity merge
```

## 6. Review point

Re-evaluate when either trigger set is met, or at the next research-mode planning
cycle. Do not build the tables in advance.

## 7. Consequences

```text
S7/S8 stay out of the current critical path
scheduler and evidence work continue
B7 independent trace DB remains the next infrastructure decision
```
