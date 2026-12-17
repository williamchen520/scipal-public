"""P0.13: verify the existing control plane is reused, not duplicated."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CANONICAL = {
    "queue": [
        "routes/agent_tasks.py",
        "services/scheduler/worker.py",
        "services/imports/queue.py",
        "services/audit/queue.py",
    ],
    "gateway": [
        "services/rag_control/gateway.py",
        "services/llm/model_gateway.py",
    ],
    "ledger": [
        "services/rag_control/ledger.py",
        "services/audit/evidence_ledger.py",
        "services/audit/ledger_store.py",
    ],
    "audit": [
        "services/governance/audit.py",
        "services/audit/chain.py",
        "services/audit/queue.py",
        "services/audit/outbox.py",
    ],
    "hitl": [
        "services/scheduler/hitl.py",
        "services/security/human_action.py",
    ],
    "bio_run": [
        "services/runtime/bio_runner.py",
        "services/runtime/bio_workflow.py",
        "services/runtime/bio_steps.py",
        "services/runtime/bio_validation.py",
    ],
    "scheduler": [
        "services/scheduler/worker.py",
        "services/scheduler/task_trace.py",
        "services/runtime/operations.py",
        "services/runtime/run_worker.py",
    ],
}


def check() -> dict[str, Any]:
    missing = {
        group: [path for path in paths if not (ROOT / path).is_file()]
        for group, paths in CANONICAL.items()
    }
    missing = {group: paths for group, paths in missing.items() if paths}
    return {
        "ok": not missing,
        "missing": missing,
        "components": {group: len(paths) for group, paths in CANONICAL.items()},
    }


def main() -> int:
    report = check()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
