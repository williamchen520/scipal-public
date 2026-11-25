# Second Real Claim Validation — dTACE-HAIC

Date: 2026-11-26

## Claim

```text
claim_hcc_dtace_haic
对大肝癌合并下腔静脉和/或右心房癌栓患者，dTACE 联合 HAIC、
分子靶向治疗与 PD-1 抑制剂，较不含 dTACE 的同类方案提高疗效且安全性可接受。
```

## Repair

Two exact candidates applied:

```text
cev_ef3ee0481dbb07 supports
  -> paper_PMC13632145_para_00049_sent_001

cev_c9781373b8ba58 underdetermines
  -> paper_PMC13615806_para_00019_sent_001
```

Snapshot:

```text
corpus-2026-11-18
```

## Gate

```text
anchors=true
evidence_snapshot=true
has_evidence=true
independent_papers=2
arbitration_resolved=true
not_stale=true
scope_formal=true
```

Evidence audit:

```text
anchored=2
missing_anchor=0
supports=1
underdetermines=1
ok=true
```

## Formal chain

```text
scope=formal
status=accepted
artifact=art_d77a7535c5ad457f
publication gate=PASS
content_hash=5bd598f7294dca3cbb93eab6bc10f1d9c5571e94d0298304cb6c017e0d7d0ff5
citation=SciPal artifact art_d77a7535c5ad457f
```

## Outputs

```text
pdf       200 application/pdf 4300 bytes
markdown  200 text/markdown 1574 bytes
docx      200 docx 37627 bytes
kb        200 application/zip 3784 bytes
kb entries: artifact.json, artifact.md, citation.txt, README.md
```

## Release

```text
release_id=rel_92053f6f137cf384
target=external
citation non-empty
```

## Negative check

```text
art_7604ffb1b3f84298 -> 409 publication gate is not PASS
```

## Note

The accepted claim includes one `underdetermines` evidence row. This is a
human research judgment, not inferred by the gate.

## DOI

```text
DOI: 10.5281/zenodo.24544884
Concept DOI: 10.5281/zenodo.24544883
Record: https://zenodo.org/records/24544884
Files: PDF + KB bundle
Status: published
```
