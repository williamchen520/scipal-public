# SciPal Desktop Shell POC

A minimal PyWebView shell for running the existing SciPal frontend outside a
browser tab. This is a POC, not a packaged desktop product.

## Setup

```powershell
pip install -r requirements-desktop.txt
python scripts/scipal_desktop.py
python scripts/scipal_desktop.py --page /package-workbench.html
cd web; npm run build
python scripts/scipal_desktop.py --web
```

The shell:

```text
starts Flask on 127.0.0.1 with an ephemeral port
generates a per-run desktop token
sets SCIPAL_DESKTOP_TOKEN before creating the app
opens a PyWebView window on the selected page
shuts down the local server when the window closes
```

`--web` serves the built Vue SPA from `web/dist` with SPA fallback for
non-API history routes. Build it first with `npm run build` in `web/`.
When `web/dist/index.html` exists, the shell defaults to that Vue SPA; if it is
missing, it falls back to the legacy `/package-workbench.html` surface.
`--legacy` forces the legacy surface, and `--page` selects a legacy page unless
`--web` is also given.

`--url http(s)://host` loads a remote SciPal frontend without starting local
Flask; this is the mode for a desktop client connected to an existing
PostgreSQL-backed SciPal service. It is incompatible with
`--web/--legacy/--page/--serve`.

`scripts/scipal_desktop_remote.py` is the thin remote-only entry point. It
contains no local backend imports and can be packaged without bundling
Python/ML services:

```powershell
python scripts/scipal_desktop_remote.py --url https://scipal.example
python scripts/scipal_desktop_remote.py --setup
python scripts/scipal_desktop_remote.py --version
python scripts/build_desktop.py --remote --dry-run
python scripts/build_desktop.py --remote --zip
```

The remote client reads its saved URL from the platform config directory
(`%APPDATA%/SciPal/desktop.json` on Windows). `--setup` opens the first-run
connection window; `--config` selects another file;
`SCIPAL_DESKTOP_CONFIG_DIR` overrides the directory. `--url` and
`SCIPAL_DESKTOP_URL` take precedence and do not require setup. `--zip` creates
`dist-desktop/<name>.zip` after a successful build.
It also writes `dist-desktop/<name>.zip.sha256`. A portable install helper is
available in `scripts/install_desktop.ps1`; see `docs/ops/desktop-release.md`.

Validated thin remote build on 2026-12-21:

```text
dist-desktop/SciPalRemote/SciPalRemote.exe --help: exit 0
total output about 35 MB
SciPalRemote.zip about 17 MB compressed
no frontend, routes, services, code_rag or plugins are bundled
```

Still missing for release: installer, code signing, auto-update and a
first-run network error/retry UX. The current zip is an unsigned POC artifact.

`--serve` starts the local backend and keeps it running without a PyWebView
window. It prints `SCIPAL_DESKTOP_SERVING` after the URL line and is intended
as a sidecar entry point for Tauri or another desktop host.

## Packaging POC

```powershell
python scripts/build_desktop.py --dry-run
pip install -r requirements-desktop.txt
python scripts/build_desktop.py
```

The build command bundles `frontend/`, `web/dist/`, routes, services,
code_rag and plugins with PyInstaller. It outputs under `dist-desktop/` and
uses `--windowed` by default. `--dry-run` prints the command without requiring
PyInstaller. This is a packaging POC; installer signing and auto-update are not
included.

Validated on Windows on 2026-12-21 with PyInstaller 6.22.3:

```text
dist-desktop/SciPalWorkbench/SciPalWorkbench.exe: exit 0 on --print-url
pywebview included
total output about 4.7 GB because the ML stack is bundled
```

The size is a productization warning, not a release-quality bundle. A Tauri
shell connecting to a remote SciPal service avoids bundling Python/ML.

`--print-url` starts the server, prints the URL and exits; useful for smoke
testing without installing PyWebView.

## Local desktop auth

The shell appends `?desktop_token=<random>` to the first page URL. The auth
hook accepts that token only when `SCIPAL_DESKTOP_TOKEN` is configured, sets a
session for the desktop user, and then the page continues using the normal
Flask session cookie. A wrong or absent token still gets the normal auth
failure.

```text
SCIPAL_DESKTOP_USER_ID       default workspace owner from tenancy bootstrap;
                             fallback user_local
SCIPAL_DESKTOP_WORKSPACE_ID  bootstrap workspace / SCIPAL_DEFAULT_WORKSPACE_ID
                             / ws_default
```

On startup the shell asks tenancy for the default workspace owner and uses that
local user for the desktop session. An explicit `SCIPAL_DESKTOP_USER_ID` still
overrides it. If tenancy is unavailable, the shell falls back to `user_local`
and the normal tenancy error path remains.

The token is generated per process and is not written to the repository.

## Boundaries

```text
no new route
no package rewrite
no SQLite fallback
PostgreSQL remains external or configured on the host
PyWebView uses the operating system WebView (WebView2 / WebKit)
no installer, code signing, auto-update or Python sidecar packaging yet
```

## Next step

Validate the shell with a real user session and then decide whether to move the
production shell to Tauri 2 with the Python backend as a managed local sidecar.
