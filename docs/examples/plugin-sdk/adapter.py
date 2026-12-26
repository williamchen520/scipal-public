"""SDK template adapter; copy to plugins/adapters/hello_tool.py."""

from __future__ import annotations


class HelloTool:
    name = "hello_tool"
    version = "0.1.0"

    def run(self, payload: dict) -> dict:
        text = str(payload.get("text") or "")
        return {"echo": text, "length": len(text)}
