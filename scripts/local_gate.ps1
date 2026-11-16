param(
  [string]$Python = "python"
)
$ErrorActionPreference = "Stop"
Write-Host "== import boundaries =="
& $Python scripts/check_import_boundaries.py --strict
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Host "== domains =="
& $Python scripts/check_domains.py --strict
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Host "== route manifest =="
& $Python scripts/export_routes.py --check
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Host "LOCAL_GATE_OK"
