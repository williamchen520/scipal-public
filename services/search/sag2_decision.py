"""Optional local decision-model scorer for SAG2 candidate ranking experiments."""
from __future__ import annotations

import json
from typing import Any, Mapping, Sequence

from services.search.sag2_expansion import Sag2Candidate


class LocalLLMDecisionModel:
    """Score candidate evidence with the configured local ModelGateway client.

    The client is injected in tests; in evaluation it is created through
    ``create_llm_client(data_class="public")``. This class never decides
    evidence truth and never promotes a claim.
    """

    def __init__(
        self,
        client: Any = None,
        *,
        data_class: str = "public",
        max_candidates: int = 12,
        context_chars: int = 300,
        candidate_chars: int = 600,
    ) -> None:
        if client is None:
            from services.review.llm_client import create_llm_client

            client = create_llm_client(data_class=data_class)
        self.client = client
        self.data_class = data_class
        self.max_candidates = max(1, int(max_candidates))
        self.context_chars = max(50, int(context_chars))
        self.candidate_chars = max(50, int(candidate_chars))
        self.calls = 0

    def _prompt(self, query: str, context: Sequence[str], candidates: Sequence[Sag2Candidate]) -> str:
        payload = {
            "query": query,
            "context": [str(item)[:self.context_chars] for item in context],
            "candidates": [
                {"id": candidate.id, "text": candidate.text[:self.candidate_chars]}
                for candidate in candidates[:self.max_candidates]
            ],
        }
        return json.dumps(payload, ensure_ascii=False, indent=2)

    def __call__(
        self,
        query: str,
        context: Sequence[str],
        candidates: Sequence[Sag2Candidate],
    ) -> dict[str, float]:
        self.calls += 1
        system = (
            "Score each candidate for relevance to the scientific query. "
            "Return JSON only as {\"scores\": {\"candidate_id\": number}}. "
            "Use scores from 0.0 to 1.0; do not invent candidate IDs."
        )
        response = self.client.chat_json(
            system,
            self._prompt(query, context, candidates),
            data_class=self.data_class,
            license_value="public",
            source="public",
            confirmed=True,
        )
        if not isinstance(response, Mapping):
            return {}
        raw_scores = response.get("scores", response)
        if not isinstance(raw_scores, Mapping):
            return {}
        allowed = {candidate.id for candidate in candidates}
        scores: dict[str, float] = {}
        for key, value in raw_scores.items():
            if str(key) not in allowed:
                continue
            try:
                scores[str(key)] = float(value)
            except (TypeError, ValueError):
                continue
        return scores
