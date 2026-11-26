# Project Release Process

## Inputs

```text
git-tracked files only
VERSION
reports/project-release-tests.json
```

## Build

```powershell
python scripts/build_project_release.py --dry-run
python scripts/build_project_release.py --build --test-record reports/project-release-tests.json
```

Outputs:

```text
dist/scipal-<version>-source.zip
dist/scipal-<version>-manifest.json
```

## Excluded

```text
data / documents / papers / images / indexes / logs
reports / worklogs / artifacts / packs
docs/plans / docs/validation / docs/audits
```

## Gate

```text
secret scan must pass
large file > 5 MB rejected
test record must exist before release
```

## Zenodo

Upload the source zip only after the snapshot is reviewed. The claim-artifact
DOI is separate from the project DOI.
