# Review Draft Workbench

## Route

```text
/reviews.html
```

## Evidence drill-down

After a review is generated or loaded from history:

```text
sentence list
  sentence_id / status / evidence count
  click a sentence
    -> GET /api/reviews/<review_id>/sentence/<sentence_id>
    -> evidence cards with paper title, page, content
```

The review store keeps sentence and evidence-card data in memory with a TTL.
If the store entry has expired, the panel is hidden instead of showing fake
evidence.

## Boundary

```text
markdown remains the reader output
sentence/evidence panel is traceability, not a new citation authority
```
