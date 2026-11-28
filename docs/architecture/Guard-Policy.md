# Guard Policy and Vocabulary Provenance

## What guard judges

```text
entities: Gene / Disease / Chemical / Variant
body landing: seen in corpus paragraphs
not judged: methods, technologies, generic topics
```

## Vocabulary sources

| Source | File | Role |
|---|---|---|
| PubTator3 | `pubtator3_vocab_candidates.tsv` | corpus-derived entity candidates |
| HGNC | `hgnc_symbols.tsv` | official gene symbols |
| MeSH | `mesh_descriptors.tsv` | disease / chemical lookup |
| openFDA | `drug_brands.tsv` | brand -> generic drug names |

Manifest:

```text
services/quality/data/lexicon_manifest.json
```

It records:

```text
version
bundle_sha256
per-file sha256 / bytes / rows
source URL / fetched_at
tier definitions
approval status
limitations
```

## Tiers

```text
curated    papers >= 2, canonical length >= 3, not broad
broad      generic terms; never flagged
weak       single-paper terms; only "seen" evidence
corpus     FTS landing fallback; methods/technology not judged
```

## Approval status

The manifest currently says:

```text
source-derived; no human vocabulary re-approval recorded
approved_by: null
```

This is intentional. Do not claim the vocabulary was human-approved if it was
not. A future approval must update the manifest and its hash.

## API

`GET /api/guard/stats` now returns:

```text
entries
surfaces
by_type
by_tier
lexicon
  version
  bundle_sha256
  sources[]
  approval
  limitations
```

`POST /api/guard/check` includes `lexicon_version` in the report.

## Rules

```text
1. Do not silently edit vocabulary TSV files; regenerate manifest hashes.
2. Do not lower a term to curated without a recorded approval.
3. Methods/technology terms are not entity failures.
4. guard is a check, not a truth oracle.
```
