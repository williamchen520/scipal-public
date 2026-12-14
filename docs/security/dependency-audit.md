# Dependency Audit

Weekly `pip-audit` run over `requirements.txt`.

- Workflow: `.github/workflows/dependency-audit.yml`
- Schedule: Monday 03:00 UTC
- Artifact: `dependency-audit-report` (JSON)
- Blocking: no. The workflow reports; a human decides whether to pin/upgrade.
- Local:

```text
pip install pip-audit==2.9.0
pip-audit -r requirements.txt --format columns --desc
```

The JSON report is the machine-readable record; the columns output is for a
quick human read in the job log.
