# Review Draft Workbench

## Route

```text
/reviews.html
```

## Evidence drill-down

After a review is generated or loaded from history:

```text
sentence list grouped by section
  collapsible section blocks
  status color: verified / rejected / weak
  no-evidence count and coverage %
  "only weak/no-evidence" filter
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

## Generate artifact

The review panel has a **生成 artifact** action. It POSTs the review JSON to
`/api/artifacts`:

```text
artifact_class = other
storage_mode   = classified
scope          = working
state          = draft
content        = review_id / topic / markdown / references / stats / warnings
```

The resulting artifact can be opened directly:

```text
/artifacts.html?artifact=art_...
```

Formal promotion and publication checks still happen in Artifact Center.

## Evidence appendix export

`下载证据附录` builds one Markdown file:

```text
review markdown
---
Appendix: Evidence trace
  section
    sentence id / status / text
      evidence card: paper title / page / content
```

It uses the same ReviewStore data as the sentence panel. If the store entry has
expired, the export refuses instead of producing a partial appendix.

## Citation coverage

The markdown view escapes text, then highlights `[n]` citations whose `n`
resolves to a reference row:

```text
[n] -> scroll to reference n
coverage = cited / references
```

Unresolved citation numbers are left as plain text and are not counted as
covered.
