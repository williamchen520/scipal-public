"""Built-in AgentRegistry wiring shared by the worker and producer."""
from __future__ import annotations

from typing import Any, Iterable

from services.agents.reference.clustering import ReferenceClusteringAgent
from services.agents.reference.bed_stats import BedStatsAgent
from services.agents.reference.bio_fixture import BioFixtureAgent
from services.agents.reference.scanpy_step import ScanpyStepAgent
from services.agents.reference.scanpy_workflow import ScanpyWorkflowAgent
from services.agents.reference.sequence_qc import SequenceQcAgent
from services.agents.registry import AgentRegistry


def build_agent_registry(extra_agents: Iterable[Any] = ()) -> AgentRegistry:
    registry = AgentRegistry()
    registry.register(ReferenceClusteringAgent())
    registry.register(BioFixtureAgent())
    registry.register(ScanpyStepAgent())
    registry.register(ScanpyWorkflowAgent())
    registry.register(SequenceQcAgent())
    registry.register(BedStatsAgent())
    for adapter in extra_agents:
        registry.register(adapter)
    return registry
