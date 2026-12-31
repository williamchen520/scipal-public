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
SciPal software release family:
Concept DOI 10.5281/zenodo.24753778
Current archived release: v0.1.5-preview
Version DOI 10.5281/zenodo.25687510

V33.97 is not archived yet. Its version DOI must be created by a human
account holder after release approval; do not bind 25687510 to V33.97.

The older claim-artifact records (for example 24544883/24544884) belong
to a separate claim artifact, not to the software release family above.
```

`scripts/zenodo_deposit.py --new-version <deposit-id> --confirm-new-version`
creates a draft new version of the same concept. Publishing that draft still
requires `--publish --confirm-publish`. The old version DOI is never changed.
