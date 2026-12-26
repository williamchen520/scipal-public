# Offline Release, Upgrade and Rollback (E13)

`scripts/offline_release.py` complements `deploy/build_offline_bundle.py`.

## Verify an offline bundle

```text
python scripts/offline_release.py verify --bundle-dir <extracted-bundle>
```

Checks:

```text
manifest.json exists and is valid
every manifest item is inside the bundle
file size and sha256 match
install.sh exists
```

## Air-gap check

```text
python scripts/offline_release.py air-gap --bundle-dir <extracted-bundle>
```

Reports network install commands (`curl`, `wget`, `pip install`, `npm
install`, `git clone`) and whether `docker save` image archives are present.

## Upgrade and rollback plans

```text
python scripts/offline_release.py plan-upgrade \
  --current 1.0.0 --target 1.1.0 --backup-path backups/pre-upgrade.dump

python scripts/offline_release.py plan-rollback \
  --from-version 1.1.0 --to-version 1.0.0 \
  --backup-path backups/pre-upgrade.dump
```

Upgrade plan:

```text
verify_bundle
take_database_backup
stop_application
apply_migrations
start_application
run_smoke_checks
```

Rollback plan is attached to every upgrade and requires a database backup
path. Rollback restores the previous application bundle and database before
starting the application.

## Environment differences

```text
environment_fingerprint(env_path)
```

Records key names, non-empty keys and a hash of normalized env content; raw
values are never returned.

## Deployment boundary

Offline bundles exclude `data/`, `documents/`, models and real `.env` files.
PostgreSQL/Redis and Helm/K8s remain optional deployment backends; the current
path is Docker Compose plus `docker save` image archives.
