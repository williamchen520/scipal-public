# Public Mirror Sync

`williamchen520/scipal-public` is a **single-commit sanitized snapshot**, not a
history mirror.

## Scope

Included: code, tests, frontend, deploy, docs/architecture, docs/releases,
docs/sdd.

Excluded: data, documents, papers, images, indexes, logs, reports, worklogs,
docs/plans, private docs, and `.github/workflows/public-sync.yml`.

## Dry run

```powershell
python scripts/sync_public_mirror.py --dry-run
```

Outputs file count and rejects possible secrets / files over 5 MB.

## Release sync

Tag a release on `dev`:

```bash
git tag v0.1.5-research-preview
git push github v0.1.5-research-preview
```

The `public-sync` workflow runs `--push` and force-updates public `main` to one
orphan snapshot commit. `PUBLIC-MIRROR.md` records source commit, time, and
version.

## Required secret

```text
PUBLIC_SYNC_TOKEN
```

GitHub token with contents write on `williamchen520/scipal-public`.
Never commit this token.

## Public policy

No private papers, corpus, manuscript drafts, data, or secrets. The public
repository is a research preview, not a production distribution.
