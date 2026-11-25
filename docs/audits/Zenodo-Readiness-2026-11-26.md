# Zenodo Readiness Assessment (2026-11-26)

## Verdict

```text
Artifact-level DOI: READY / already published
Whole-project Zenodo release: NOT READY
```

The existing Zenodo record is a claim sign-off artifact, not the SciPal project.

## Already satisfied

```text
artifact canonical JSON
publication gate
release approval
PDF + KB bundle
DOI 10.5281/zenodo.24544884
concept DOI 10.5281/zenodo.24544883
two real claims end-to-end
```

## Project-level blockers

```text
1. No sanitized project snapshot for release.
   public mirror sync was removed.
2. No final secret scan of the proposed release tree.
3. No clean release tag / version freeze.
4. Test coverage is not sufficient for a software release.
5. Private data directories must be excluded explicitly.
6. R6 CI enforcement is blocked by GitHub Free private-repo rules.
```

## Minimum project release package

```text
source snapshot (sanitized)
README + LICENSE + CITATION.cff
requirements / environment lock
test command + result
CHANGELOG or release notes
metadata: title, version, creators, license, keywords
files: source zip + PDF/README
```

## Decision

```text
Publish claim artifacts: yes, already done.
Publish SciPal as a project: wait until the blockers above are closed.
```

The project release must be labeled **research preview**, not production.
