# DOI Versioning Policy

## Rule

A published Zenodo record is immutable. Never overwrite a published DOI.

```text
Concept DOI  = the work / claim family
Version DOI  = one artifact snapshot
```

## Revision flow

```text
claim revision
-> new artifact + new publication gate
-> new release approval
-> Zenodo new version of the same concept
-> new version DOI
```

Old version DOI remains citable and unchanged.

## Current state

```text
art_d77a7535c5ad457f
DOI 10.5281/zenodo.24544884
Concept DOI 10.5281/zenodo.24544883
```

No automated new-version command yet. It must be human-approved because
publishing a version is irreversible.
