"""LLM-enriched section summaries (optional, local Ollama via ModelGateway)."""

from __future__ import annotations

from typing import Callable, Optional

from services.llm.model_gateway import ModelGateway
from services.review.llm_client import LLMClient


def _call_ollama(model: str, prompt: str, host: str = "http://127.0.0.1:11434") -> str:
    gateway = ModelGateway(
        LLMClient(provider="ollama", model=model, host=host),
        data_class="internal",
        local_only=True,
    )
    return gateway.chat("", prompt, data_class="internal", temperature=0.1)


def summarize(
    title: str,
    text: str,
    model: str = "qwen2.5:3b",
    llm: Optional[Callable[[str], str]] = None,
) -> str:
    prompt = (
        "Summarize the following section in 2 concise sentences. Keep numbers and "
        "clinical claims exact; do not add information.\n"
        f"Section: {title}\nText: {text[:1500]}\nSummary:"
    )
    try:
        raw = llm(text) if llm else _call_ollama(model, prompt)
    except Exception:  # noqa: BLE001
        return ""
    cleaned = " ".join((raw or "").split()).strip().strip('"')
    if 10 <= len(cleaned) <= 600:
        return cleaned
    return ""
