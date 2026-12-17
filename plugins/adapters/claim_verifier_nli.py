"""Adapter A0: existing LLM NLI classifier."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from services.claims import nli
from services.plugins.claim_contracts import (
    ClaimInput,
    ClaimVerification,
    ClaimVerifierAdapter,
    EvidenceInput,
)


class LLMClaimVerifier(ClaimVerifierAdapter):
    name = "claim-verifier-nli"
    version = "0.1.0"

    def __init__(self, llm_client: Any = None):
        self.llm_client = llm_client
        self.manifest = None

    def bind_manifest(self, manifest: Any) -> None:
        self.manifest = manifest
        if self.llm_client is not None:
            return
        if getattr(manifest, "model_binding", None):
            from services.llm.plugin_binding import create_plugin_gateway

            self.llm_client = create_plugin_gateway(manifest)

    def _llm_client(self) -> Any:
        if self.llm_client is None:
            try:
                from services.review.llm_client import create_llm_client

                self.llm_client = create_llm_client()
            except Exception:  # noqa: BLE001 - adapter must load without a provider
                self.llm_client = None
        return self.llm_client

    def verify(
        self,
        claim: ClaimInput,
        evidence: List[EvidenceInput],
        *,
        options: Optional[Dict[str, Any]] = None,
    ) -> List[ClaimVerification]:
        llm_client = self._llm_client()
        model = str(getattr(llm_client, "model", "") or "llm-nli")
        results: List[ClaimVerification] = []
        for item in evidence:
            raw = nli.classify(claim.text, item.quote, llm_client=llm_client)
            results.append(
                ClaimVerification(
                    evidence_id=item.evidence_id,
                    relation=raw["relation"],
                    confidence=float(raw.get("confidence") or 0.0),
                    rationale=str(raw.get("reason") or ""),
                    model=model,
                )
            )
        return results
