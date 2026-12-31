"""P0.11: create a ModelGateway from one plugin's independent binding."""
from __future__ import annotations

import os
from typing import Any, Mapping

from services.llm.model_gateway import ModelGateway
from services.review.llm_client import LLMClient, resolve_max_retries


def create_plugin_gateway(
    manifest: Any,
    *,
    environ: Mapping[str, str] | None = None,
    data_class: str = "internal",
    local_only: bool = True,
) -> ModelGateway:
    binding = getattr(manifest, "model_binding", None) or {}
    provider = str(binding.get("provider") or "").strip()
    model = str(binding.get("model") or "").strip()
    if not provider or not model:
        raise ValueError("plugin model_binding requires provider and model")
    env = os.environ if environ is None else environ
    key_ref = str(binding.get("api_key_ref") or "").strip()
    api_key = env.get(key_ref, "") if key_ref else ""
    if provider == "openai":
        host = env.get(
            "SCIPAL_LLM_BASE_URL",
            "https://dashscope.aliyuncs.com/compatible-mode/v1",
        )
    else:
        host = env.get("SCIPAL_LLM_HOST", "http://localhost:11434")
    client = LLMClient(
        provider=provider,
        model=model,
        host=host,
        api_key=api_key or None,
        timeout=int(env.get("SCIPAL_LLM_TIMEOUT", "1800")),
        max_retries=resolve_max_retries(environ=env),
        temperature=float(env.get("SCIPAL_LLM_TEMPERATURE", "0.3")),
    )
    return ModelGateway(client, data_class=data_class, local_only=local_only)
