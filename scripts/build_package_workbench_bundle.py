#!/usr/bin/env python3
"""Build a Package Workbench JSON bundle from a real package root."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from code_rag.bio_rules import evaluate_bio_rules
from code_rag.code_intelligence import CodeIntelligence
from services.runtime.canonical_json import sha256_hex


def _load(path: str | None) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8")) if path else None


def bundle_digest(bundle: dict[str, Any]) -> str:
    body = {key: value for key, value in bundle.items() if key != "bundle_digest"}
    return "sha256:" + sha256_hex(body)


def build_bundle(
    root: str | Path, *, snapshot_id: str = "", commit: str = "",
    language: str = "auto", gate: dict[str, Any] | None = None,
    diagnostics: dict[str, Any] | None = None,
    plan: dict[str, Any] | None = None,
    compatibility: dict[str, Any] | None = None,
) -> dict[str, Any]:
    tools = CodeIntelligence(
        root, snapshot_id=snapshot_id, commit=commit, language=language,
    )
    bundle: dict[str, Any] = {
        "profile": tools.profile.to_dict(),
        "graph": tools.graph.to_dict(),
        "rules": evaluate_bio_rules(tools.profile),
    }
    if diagnostics is not None:
        if "available" not in diagnostics and "diagnostics" in diagnostics:
            from code_rag.architecture_diagnostics import normalize_architecture_diagnostics
            diagnostics = normalize_architecture_diagnostics(
                diagnostics, snapshot_id=snapshot_id, commit=commit, top_k=10,
            )
        bundle["architecture_diagnostics"] = diagnostics
    if gate is not None:
        bundle["proposal_gate"] = gate
    if plan is not None:
        bundle["plan"] = plan
    if compatibility is not None:
        bundle["compatibility"] = compatibility
    bundle["bundle_digest"] = bundle_digest(bundle)
    return bundle


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--snapshot-id", default="")
    parser.add_argument("--commit", default="")
    parser.add_argument("--language", default="auto")
    parser.add_argument("--gate", default="")
    parser.add_argument("--diagnostics", default="")
    parser.add_argument("--plan", default="")
    parser.add_argument("--compatibility", default="")
    args = parser.parse_args(argv)
    bundle = build_bundle(
        args.root, snapshot_id=args.snapshot_id, commit=args.commit,
        language=args.language, gate=_load(args.gate),
        diagnostics=_load(args.diagnostics), plan=_load(args.plan),
        compatibility=_load(args.compatibility),
    )
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(bundle, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
