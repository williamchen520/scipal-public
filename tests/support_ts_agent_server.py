"""Minimal fake Pi/TS Agent command used by provider tests."""
from __future__ import annotations

import json
import os
import sys

proposal = {
    "summary": "adds qc wrapper",
    "files": [{
        "path": "src/a.py",
        "content": "def normalize(x):\n    return x\n",
    }],
    "citations": ["E1"],
}

for line in sys.stdin:
    request = json.loads(line)
    if request.get("protocol") != "scipal.ts-agent.v1":
        print(json.dumps({"error": "bad protocol"}), flush=True)
        continue
    if any(key in os.environ for key in (
        "SCIPAL_CORE_DSN", "SCIPAL_CODE_DSN", "SCIPAL_PG_DSN",
        "SCIPAL_AUTH_DSN", "SCIPAL_TRACE_DSN", "SCIPAL_HUMAN_ACTION_TOKEN",
    )):
        print(json.dumps({"error": "forbidden env leaked"}), flush=True)
        continue
    if "BioContextPack (bounded provider view" not in str(request.get("user") or ""):
        print(json.dumps({"error": "context handoff missing"}), flush=True)
        continue
    anchor = str(os.environ.get("SCIPAL_TS_AGENT_CONTEXT_ANCHOR") or "").strip()
    if not anchor:
        print(json.dumps({"error": "context anchor env missing"}), flush=True)
        continue
    try:
        anchor_json = json.loads(anchor)
    except json.JSONDecodeError:
        print(json.dumps({"error": "context anchor env invalid"}), flush=True)
        continue
    if not anchor_json.get("context_digest"):
        print(json.dumps({"error": "context anchor digest missing"}), flush=True)
        continue
    print(json.dumps({"text": json.dumps(proposal)}, ensure_ascii=False), flush=True)
