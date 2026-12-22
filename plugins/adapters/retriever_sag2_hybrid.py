"""Experimental removable retriever plugin: hybrid + SAG2-style expansion."""
from __future__ import annotations

from dataclasses import replace
from typing import Any, Dict, List, Optional

from services.plugins.retriever_contracts import RetrieverAdapter, RetrieverCandidate
from services.search.sag2_expansion import Sag2Candidate, Sag2Config, expand_candidates


class SAG2HybridRetriever(RetrieverAdapter):
    name = "retriever-sag2-hybrid"
    version = "0.1.0"

    def __init__(self, searcher=None, config: Sag2Config | None = None):
        if searcher is None:
            from services.search.hybrid_search import HybridSearch

            searcher = HybridSearch()
        self.searcher = searcher
        self.config = config or Sag2Config(
            initial_pool=20,
            protected_top=5,
            seed_count=10,
            activated_terms=20,
            rounds=2,
            final_pool=20,
        )

    @staticmethod
    def _rows(result: Dict[str, Any]) -> List[Dict[str, Any]]:
        return list(result.get("results") or [])

    @staticmethod
    def _candidate(row: Dict[str, Any]) -> Sag2Candidate:
        para_id = str(row.get("para_id") or "")
        if not para_id:
            para_id = str(row.get("node_id") or row.get("id") or "")
        return Sag2Candidate(
            id=para_id,
            text=str(row.get("text") or ""),
            score=float(row.get("rrf_score", row.get("score", 0.0)) or 0.0),
            metadata={
                "paper_id": str(row.get("paper_id") or ""),
                "para_id": para_id,
            },
        )

    def _search(self, query: str, corpus: List[str], top_k: int) -> List[Sag2Candidate]:
        result = self.searcher.search(
            query,
            top_k=max(1, min(100, int(top_k))),
            rerank=False,
            expand_queries=False,
            filters={"paper_ids": corpus},
            diversify=False,
        )
        return [self._candidate(row) for row in self._rows(result)]

    def retrieve(
        self,
        query: str,
        *,
        corpus: List[str],
        top_k: int = 10,
        options: Optional[Dict[str, Any]] = None,
    ) -> List[RetrieverCandidate]:
        options = options or {}
        config = replace(
            self.config,
            rounds=int(options.get("rounds", self.config.rounds)),
            initial_pool=int(options.get("initial_pool", self.config.initial_pool)),
            final_pool=int(options.get("final_pool", self.config.final_pool)),
        )
        initial = self._search(query, corpus, config.initial_pool)
        result = expand_candidates(
            query,
            initial,
            lambda base_query, terms, limit: self._search(
                " ".join([base_query, *terms]).strip(), corpus, limit
            ),
            config=config,
        )
        return [
            RetrieverCandidate(
                paper_id=str(candidate.metadata.get("paper_id") or ""),
                node_id=candidate.id,
                text=candidate.text,
                score=float(candidate.score),
                rank=index + 1,
            )
            for index, candidate in enumerate(result.candidates[:top_k])
        ]
