# Refactor: remote desktop first-run configuration

[OVERWRITE_ALLOW]

`scripts/scipal_desktop_remote.py` changes from a URL-only entry point to a
first-run-capable thin client:

```text
--url / SCIPAL_DESKTOP_URL
--config / SCIPAL_DESKTOP_CONFIG_DIR
--setup
--version
persisted URL settings
PyWebView setup bridge
```

The existing `--url`, `--width`, `--height` and `--print-url` interfaces are
preserved. New tests in `tests/test_desktop_config.py` cover URL persistence,
invalid URL rejection and the setup bridge.

This overwrite is limited to the desktop client entry point; no backend routes
or architecture files change.
