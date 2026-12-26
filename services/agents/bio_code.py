"""BioAgent code-authoring provider factory and compatibility exports."""
from __future__ import annotations

import os
from typing import Any, Callable, Iterable, Sequence

from services.agents.bio_code_contracts import (
    ARTIFACT_STATUSES,
    DATA_ACCESS,
    DEFAULT_CODE_AUTHORING_PROVIDER,
    ROLES,
    BioCodeCapability,
    CodeAnalysis,
    CodeAnalysisRequest,
    CodeArtifact,
    CodeAuthoringError,
    CodeAuthoringProvider,
    CodeAuthoringRequest,
    CodeProposal,
    CodeRepairRequest,
    LocalCodeAuthoringProvider,
)


def build_code_authoring_provider(
    search: Callable[[str, int], Iterable[dict[str, Any]]],
    complete: Callable[[str, str], str] | None = None,
    *,
    provider: str | None = None,
    model: str = "",
    dsh_command: Sequence[str] | None = None,
    dsh_cwd: str | None = None,
    dsh_permission_handler: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
    ts_agent_command: Sequence[str] | None = None,
    ts_agent_cwd: str | None = None,
    architecture_diagnostics: Callable[[], dict[str, Any]] | None = None,
) -> CodeAuthoringProvider:
    """Build the BioAgent code provider; local SciPal is the default.

    DSH is an explicit opt-in provider, not the default and not a runtime
    dependency. The local path uses SciPal CodeRAG/search plus an injected
    SciPal model completion callable.
    """
    name = (
        provider
        or os.environ.get("SCIPAL_BIO_CODE_PROVIDER", "")
        or DEFAULT_CODE_AUTHORING_PROVIDER
    ).strip().lower()
    if name in {"local", "local_model", "scipal"}:
        if complete is None:
            raise CodeAuthoringError(
                "local code provider requires a completion callable",
                "local_completion_required",
            )
        return LocalCodeAuthoringProvider(
            search, complete, provider="local_model", model=model,
            architecture_diagnostics=architecture_diagnostics,
        )
    if name in {"dsh", "dsh_acp"}:
        if architecture_diagnostics is not None:
            raise CodeAuthoringError(
                "architecture diagnostics require the local provider",
                "diagnostics_provider_unsupported",
            )
        from services.agents.dsh_acp import DshAcpCodeAuthoringProvider

        return DshAcpCodeAuthoringProvider(
            search,
            command=dsh_command,
            cwd=dsh_cwd,
            provider="dsh",
            model=model,
            permission_handler=dsh_permission_handler,
        )
    if name in {"ts_agent", "tsagent", "pi_agent", "pi"}:
        if architecture_diagnostics is not None:
            raise CodeAuthoringError(
                "architecture diagnostics require the local provider",
                "diagnostics_provider_unsupported",
            )
        from services.agents.ts_agent import TsAgentCodeAuthoringProvider

        return TsAgentCodeAuthoringProvider(
            search,
            command=ts_agent_command,
            cwd=ts_agent_cwd,
            provider="ts_agent",
            model=model,
        )
    raise CodeAuthoringError(
        f"unknown code authoring provider: {name!r}",
        "unknown_code_provider",
    )
