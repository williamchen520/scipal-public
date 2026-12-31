#!/usr/bin/env python3
"""Run the Harness live code-model quality regression.

The tasks are public tiny-repo fixtures. Cloud use is explicit and only the
selected model/runtime variables are loaded from an optional env file.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from code_rag.code_intelligence import CodeIntelligence
from scripts.bench_ts_agent_providers import (
    _sandbox_test_runner,
    search_from_intelligence,
)
from scripts.code_sandbox import image_id
from services.agents.bio_code import build_code_authoring_provider
from services.harness.code_model_regression import (
    run_code_model_quality_regression,
)
from services.review.llm_client import create_llm_client

ENV_KEYS = {
    "SCIPAL_LLM_PROVIDER",
    "SCIPAL_LLM_MODEL",
    "SCIPAL_LLM_BASE_URL",
    "SCIPAL_LLM_API_KEY",
    "SCIPAL_LLM_TIMEOUT",
    "SCIPAL_MODEL_DATA_CLASS",
    "SCIPAL_MODEL_GATEWAY_LOCAL_ONLY",
    "SCIPAL_HARNESS_DSN",
}


def load_env_file(path: str) -> None:
    if not path:
        return
    for line in Path(path).expanduser().read_text(encoding="utf-8-sig").splitlines():
        if "=" not in line or line.lstrip().startswith("#"):
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if key in ENV_KEYS:
            os.environ[key] = value.strip()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", default="")
    parser.add_argument("--tasks", default="eval/code_model_quality_tasks.jsonl")
    parser.add_argument("--baseline", default="eval/code_model_quality_baseline.json")
    parser.add_argument("--repo", default="eval/fixtures/tiny_py_repo")
    parser.add_argument("--output", default="")
    parser.add_argument(
        "--allow-cloud",
        action="store_true",
        help="allow the configured cloud model for the public fixture",
    )
    args = parser.parse_args()
    load_env_file(args.env_file)
    tasks_path = (ROOT / args.tasks).resolve() if not Path(args.tasks).is_absolute() else Path(args.tasks)
    baseline_path = (ROOT / args.baseline).resolve() if not Path(args.baseline).is_absolute() else Path(args.baseline)
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    expected_model = str(baseline.get("model") or "")
    configured_model = os.environ.get("SCIPAL_LLM_MODEL", "").strip()
    if expected_model and configured_model != expected_model:
        print(json.dumps({
            "error": "configured model does not match quality baseline",
            "expected_model": expected_model,
            "configured_model": configured_model,
            "code": "model_config_mismatch",
        }))
        return 2
    if args.allow_cloud:
        os.environ["SCIPAL_MODEL_GATEWAY_LOCAL_ONLY"] = "0"
    temperature = float(baseline.get("temperature") or 0.0)

    def complete(system_prompt: str, user_prompt: str) -> str:
        client = create_llm_client(data_class="public")
        return client.chat(
            system_prompt,
            user_prompt,
            data_class="public",
            license_value="public",
            source="public",
            confirmed=True,
            temperature=temperature,
        )

    repo = (ROOT / args.repo).resolve() if not Path(args.repo).is_absolute() else Path(args.repo)
    tools = CodeIntelligence(repo, snapshot_id="code-model-quality", commit="code-model-quality")
    search = lambda query, top_k: search_from_intelligence(tools, query, top_k)
    provider = build_code_authoring_provider(
        search,
        complete,
        provider="local_model",
        model=expected_model,
    )
    sandbox_image = str(baseline.get("sandbox_image") or "")
    report = run_code_model_quality_regression(
        provider,
        tasks_path=tasks_path,
        baseline=baseline,
        test_runner=_sandbox_test_runner,
        image_digest=image_id(sandbox_image) if sandbox_image else "",
    )
    report["tasks_file"] = str(tasks_path)
    report["baseline_file"] = str(baseline_path)
    report["repo"] = str(repo)
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text, encoding="utf-8")
    summary = {
        "status": report["status"],
        "model_ref": report["model_ref"],
        "snapshot_id": report["snapshot_id"],
        "suite_run_id": report["suite_run_id"],
        "metrics": report["metrics"],
        "passed_assertions": sum(1 for item in report["suite_assertions"] if item["passed"]),
        "assertions": len(report["suite_assertions"]),
        "cases": [
            {
                "task_id": item["task_id"],
                "test_status": item["test_status"],
                "failure_stage": item["failure_stage"],
                "status": item["status"],
            }
            for item in report["cases"]
        ],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
