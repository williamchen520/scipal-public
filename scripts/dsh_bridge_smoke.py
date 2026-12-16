#!/usr/bin/env python3
"""DSH <-> SciPal MCP bridge smoke test.

This does not start DSH. It connects to the same MCP servers that the DSH
profile starts, checks the contract tool names, and calls one safe tool.

Run:
  python scripts/dsh_bridge_smoke.py
  python scripts/dsh_bridge_smoke.py --json
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "packages" / "dsh-scipal" / "bridge-contract.json"


def parse_dsh_version(text: str) -> str:
    match = re.search(r"v?(\d+\.\d+\.\d+)", str(text or ""))
    return match.group(1) if match else ""


def installed_dsh_version() -> str:
    """Read the installed DSH version; empty means it cannot be verified."""
    override = os.environ.get("DSH_VERSION", "").strip()
    if override:
        return parse_dsh_version(override)
    exe = os.environ.get("DSH_EXE", "").strip()
    if not exe:
        local = os.environ.get("LOCALAPPDATA", "")
        if local:
            candidate = Path(local) / "Programs" / "DeepSeek Harness" / "DeepSeek Harness.exe"
            if candidate.exists():
                exe = str(candidate)
    if not exe:
        exe = shutil.which("DeepSeek Harness.exe") or shutil.which("dsh") or ""
    if not exe or not Path(exe).exists():
        return ""
    try:
        completed = subprocess.run(
            [exe, "--version"], capture_output=True, text=True, timeout=15, check=False
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return parse_dsh_version((completed.stdout or "") + " " + (completed.stderr or ""))


async def check_server(item: dict, timeout: float) -> dict:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    env = dict(os.environ)
    env.setdefault("PYTHONUTF8", "1")
    env.setdefault("NO_PROXY", "127.0.0.1,localhost")
    env.setdefault("no_proxy", "127.0.0.1,localhost")
    env.setdefault("SCIPAL_BASE_URL", "http://127.0.0.1:5000")
    env_file = env.get("SCIPAL_API_ENV_FILE", "")
    if not env_file and Path(r"G:\sciPal_deploy\deploy\.env").exists():
        env["SCIPAL_API_ENV_FILE"] = r"G:\sciPal_deploy\deploy\.env"

    params = StdioServerParameters(
        command=sys.executable,
        args=[str(ROOT / item["script"])],
        cwd=str(ROOT),
        env=env,
    )
    result = {"server": item["server"], "ok": False, "tools": [], "smoke": None, "error": ""}
    try:
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                listed = await session.list_tools()
                names = sorted(tool.name for tool in listed.tools)
                result["tools"] = names
                missing = sorted(set(item.get("tools") or []) - set(names))
                if missing:
                    raise RuntimeError(f"missing tools: {missing}")
                smoke = item.get("smoke")
                if smoke:
                    called = await session.call_tool(
                        smoke["tool"], smoke.get("arguments") or {}
                    )
                    text = " ".join(
                        block.text for block in (called.content or []) if hasattr(block, "text")
                    )
                    result["smoke"] = {"tool": smoke["tool"], "is_error": bool(getattr(called, "is_error", getattr(called, "isError", False))), "text": text[:300]}
                    if bool(getattr(called, "is_error", getattr(called, "isError", False))):
                        raise RuntimeError(f"smoke tool failed: {text[:200]}")
                result["ok"] = True
    except Exception as exc:  # noqa: BLE001
        underlying = exc
        while isinstance(underlying, BaseExceptionGroup) and underlying.exceptions:
            underlying = underlying.exceptions[0]
        result["error"] = f"{type(underlying).__name__}: {underlying}"[:500]
    return result


async def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--timeout", type=float, default=30.0)
    parser.add_argument("--dsh-version", default="", help="override installed DSH version (e.g. 24.21.0)")
    parser.add_argument(
        "--skip-version-check",
        action="store_true",
        help="do not fail when the installed DSH version cannot be verified or differs",
    )
    args = parser.parse_args()
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    results = []
    for item in contract.get("servers", []):
        results.append(await check_server(item, args.timeout))
    expected_version = str(contract.get("tested_dsh_version") or "")
    actual_version = parse_dsh_version(args.dsh_version) if args.dsh_version else installed_dsh_version()
    version_match = bool(expected_version and actual_version and actual_version == expected_version)
    payload = {
        "contract_version": contract.get("contract_version"),
        "tested_dsh_version": contract.get("tested_dsh_version"),
        "installed_dsh_version": actual_version,
        "dsh_version_match": version_match,
        "ok": all(item["ok"] for item in results) and (version_match or args.skip_version_check),
        "servers": results,
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(
            f"contract={payload['contract_version']} dsh_expected={expected_version} "
            f"dsh_installed={actual_version or 'unknown'} version_match={version_match}"
        )
        if not version_match and not args.skip_version_check:
            print("VERSION_MISMATCH: validate this DSH install before updating tested_dsh_version")
        for item in results:
            mark = "OK" if item["ok"] else "FAIL"
            print(f"{mark:4} {item['server']:20} tools={','.join(item['tools'])}")
            if item["smoke"]:
                print(f"     smoke={item['smoke']['tool']} error={item['smoke']['is_error']}")
            if item["error"]:
                print(f"     error={item['error']}")
        print("PASS" if payload["ok"] else "FAIL")
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
