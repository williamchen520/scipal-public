# Scripts Boundary

The application base must not import `scripts/`; scripts are operator tools, not
runtime modules.

## Checked app paths

```text
services/
routes/
plugins/
api_server.py
api_server_factory.py
```

One explicit exception exists:

```text
services/scheduler/sandbox.py:scripts.code_sandbox
```

It is frozen in `scripts/app_script_import_allowlist.txt`.

## Script SQLite

Every `sqlite3.connect(` under `scripts/` must be registered in
`scripts/sqlite_script_allowlist.txt`. The H5 reference receiver is registered;
it is standalone and has no app references.

## Enforcement

```powershell
python scripts/check_scripts_boundary.py
```

Runs in the `arch-guard` validate job and in the pre-commit hook. A new app import
or a new script SQLite connection fails until an explicit boundary review updates
the allowlist.
