"""Model-agnostic code provider backed by Code Intelligence tool evidence."""
from __future__ import annotations

from typing import Any, Callable

from code_rag.code_intelligence import CodeIntelligence
from services.agents.bio_code import (
    CodeAnalysis,
    CodeAnalysisRequest,
    CodeAuthoringRequest,
    CodeProposal,
    CodeRepairRequest,
    LocalCodeAuthoringProvider,
)


class ToolCodeAuthoringProvider:
    """A provider that can only see bounded evidence from the C2 gateway."""

    def __init__(
        self, tools: CodeIntelligence, complete: Callable[[str, str], str],
        *, provider: str = "tool_gateway", model: str = "",
    ) -> None:
        self.tools = tools
        self._complete = complete
        self.provider = provider
        self.model = model
        self._local = LocalCodeAuthoringProvider(
            self._search, complete, provider=provider, model=model,
            architecture_diagnostics=lambda: self.tools.architecture_diagnostics(
                scope="package", top_k=5,
            ),
        )

    def _search(self, query: str, top_k: int) -> list[dict[str, Any]]:
        limit = max(1, min(int(top_k), 20))
        hits = self.tools.symbol_search(query, limit=limit)["hits"]
        if not hits:
            for token in sorted({part for part in str(query).split() if len(part) > 1})[:8]:
                hits.extend(self.tools.symbol_search(token, limit=limit)["hits"])
        names = list(dict.fromkeys(item["node"]["name"] for item in hits))
        if not names:
            return []
        bundle = self.tools.compose_context(names, budget_tokens=800, max_chars=3000)
        result = []
        for item in bundle["evidence"]:
            node = item["node"]
            result.append({
                "unit_id": node["node_id"], "symbol_name": node["name"],
                "path": node["path"], "start_line": node["start_line"],
                "end_line": node["end_line"], "snippet": item["snippet"]["text"],
                "ref": self.tools.profile.commit,
                "package_version": self.tools.profile.version,
                "environment_id": self.tools.profile.environment.get("environment_id", ""),
            })
        return result[:limit]

    def analyze(self, request: CodeAnalysisRequest) -> CodeAnalysis:
        return self._local.analyze(request)

    def propose(self, request: CodeAuthoringRequest) -> CodeProposal:
        return self._local.propose(request)

    def propose_tests(self, request: CodeAuthoringRequest) -> CodeProposal:
        return self._local.propose_tests(request)

    def repair(self, request: CodeRepairRequest) -> CodeProposal:
        return self._local.repair(request)

    def architecture_diagnostics(self, **kwargs: Any) -> dict[str, Any]:
        return self.tools.architecture_diagnostics(**kwargs)
