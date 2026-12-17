"""P0.1: list relocation-sensitive paths, env knobs and local service defaults."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
RUNTIME_ROOTS = ("services", "routes", "config")
ABSOLUTE_PATH = re.compile(
    r"(?<![A-Za-z0-9])(?:[A-Za-z]:[\\/]|/(?:home|Users|workspace)/)"
)
ENV_KEY = re.compile(r"^([A-Z][A-Z0-9_]+)=", re.MULTILINE)

PATH_DEFAULTS = {
    "SCIPAL_DATA_DIR": "data/",
    "SCIPAL_DOCUMENTS_DIR": "documents/",
    "SCIPAL_XML_DIR": "documents_xml/",
    "SCIPAL_LOGS_DIR": "logs/",
    "SCIPAL_MODELS_DIR": "models/",
    "SCIPAL_DB_PATH": "data/research.db",
    "SCIPAL_CHROMA_PATH": "data/chroma",
}
LOCAL_SERVICES = {
    "postgres": ["SCIPAL_PG_DSN", "SCIPAL_CORE_DSN", "SCIPAL_CODE_READ_DSN"],
    "ollama": ["SCIPAL_LLM_HOST", "SCIPAL_LLM_PROVIDER"],
    "code_api": ["SCIPAL_CODE_API_URL"],
    "tes": ["SCIPAL_HPC_TES_URL", "SCIPAL_HPC_TES_TOKEN"],
    "slurm": [
        "SCIPAL_HPC_SBATCH_BIN", "SCIPAL_HPC_SQUEUE_BIN",
        "SCIPAL_HPC_SACCT_BIN", "SCIPAL_HPC_SCANCEL_BIN",
    ],
}


def audit() -> dict[str, Any]:
    hits: list[str] = []
    for base in RUNTIME_ROOTS:
        for path in sorted((ROOT / base).rglob("*.py")):
            for line_no, line in enumerate(path.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                if ABSOLUTE_PATH.search(line):
                    hits.append(
                        f"{path.relative_to(ROOT).as_posix()}:{line_no}"
                    )
    example = ROOT / ".env.example"
    env_vars = sorted(set(ENV_KEY.findall(example.read_text(encoding="utf-8")))) if example.exists() else []
    return {
        "absolute_path_hits": hits,
        "env_example_variables": env_vars,
        "path_defaults": PATH_DEFAULTS,
        "local_services": LOCAL_SERVICES,
        "data_defaults": ["data/", "documents/", "logs/", "models/"],
    }


def main() -> int:
    print(json.dumps(audit(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
