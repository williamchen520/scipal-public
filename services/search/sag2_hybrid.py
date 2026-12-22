"""Experimental hybrid_sag2 literature retrieval composition.

The path is disabled unless explicitly enabled with
``SCIPAL_SAG2_LITERATURE_MODE=1``. It is a composition layer for experiments,
not a production default.
"""
from __future__ import annotations

import os
from typing import Any, Callable, Mapping, Sequence

from services.search.sag2_expansion import Sag2Config
from services.search.sag2_literature_adapter import expand_literature

FLAG = "SCIPAL_SAG2_LITERATURE_MODE"


def sag2_literature_enabled(environ: Mapping[str, str] | None = None) -> bool:
    env = os.environ if environ is None else environ
    return str(env.get(FLAG, "")).strip().lower() in {"1", "true", "yes", "on"}


class HybridSag2Retriever:
    """Compose a base literature search callable with bounded expansion.

    The base callable receives ``(query, top_k)`` and returns evidence JSON.
    When the experiment flag is off, the base callable is returned unchanged
    and no SAG2 retrieval is performed.
    """

    def __init__(
        self,
        search_fn: Callable[[str, int], Sequence[Mapping[str, Any]]],
        *,
        config: Sag2Config | None = None,
        enabled: bool | None = None,
        environ: Mapping[str, str] | None = None,
        score_fn: Callable[[str, list[str], list[Any]], Mapping[str, float]] | None = None,
    ) -> None:
        self.search_fn = search_fn
        self.config = config
        self.enabled = (
            sag2_literature_enabled(environ) if enabled is None else bool(enabled)
        )
        self.score_fn = score_fn

    def retrieve(self, query: str, top_k: int = 10) -> dict[str, Any]:
        if not self.enabled:
            return {
                "query": query,
                "evidence": list(self.search_fn(query, top_k)),
                "retrieval": {"backend": "hybrid", "sag2": False},
            }
        initial_pool = max(top_k, int((self.config or Sag2Config()).initial_pool))
        initial = list(self.search_fn(query, initial_pool))
        result, evidence = expand_literature(
            query, initial, self.search_fn, config=self.config, score_fn=self.score_fn,
        )
        return {
            "query": query,
            "evidence": evidence[:top_k],
            "retrieval": {
                "backend": "hybrid_sag2",
                "sag2": True,
                "rounds_used": result.rounds_used,
                "activated_rounds": result.activated_terms,
            },
        }
