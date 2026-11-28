"""Versioned Harness baselines for core flows and bio plugin contracts.

These are fixture-level baselines: they lock the shape and critical values that
core flows and bio artifacts must keep. They do not call production services;
the seed script only writes TrialSpec rows into `harness.trials`.
"""
from __future__ import annotations

from services.harness.contracts import TrialSpec

BASELINE_VERSION = "2026-11-28.1"

CORE_TRIALS = (
    TrialSpec(
        trial_id="baseline_arbitration_case_decision",
        name="core: arbitration case -> decision",
        agent_ref="core.arbitration",
        assertions=(
            {"name": "decision", "kind": "exact", "path": "decision", "expected": "accept_main"},
            {"name": "status", "kind": "exact", "path": "status", "expected": "closed"},
            {"name": "audit", "kind": "exact", "path": "audit_event", "expected": "arbitration.decided"},
        ),
    ),
    TrialSpec(
        trial_id="baseline_claims_formal_gate",
        name="core: claims working -> formal gate",
        agent_ref="core.claims",
        assertions=(
            {"name": "scope", "kind": "exact", "path": "scope", "expected": "formal"},
            {"name": "evidence", "kind": "range", "path": "evidence_count", "min": 1},
            {"name": "anchor", "kind": "exact", "path": "anchor_status", "expected": "current"},
        ),
    ),
    TrialSpec(
        trial_id="baseline_hitl_review_transition",
        name="core: HITL reviewing -> accepted",
        agent_ref="core.hitl",
        assertions=(
            {"name": "state", "kind": "exact", "path": "state", "expected": "accepted_main"},
            {"name": "human", "kind": "exact", "path": "human_action", "expected": "approve"},
            {"name": "audit", "kind": "exact", "path": "audit_event", "expected": "hitl.transitioned"},
        ),
    ),
)

BIO_TRIALS = (
    TrialSpec(
        trial_id="bio_artifact_contract",
        name="bio: artifact contract",
        agent_ref="bio.artifact",
        assertions=(
            {"name": "type", "kind": "exact", "path": "evidence_type", "expected": "bio_analysis"},
            {"name": "tool", "kind": "exact", "path": "source_tool", "expected": "scanpy"},
            {"name": "resolution", "kind": "range", "path": "run_params.resolution", "min": 0.5, "max": 2.0},
            {"name": "audit", "kind": "contains", "path": "audit_trace_ref", "expected": "artifact://"},
        ),
    ),
    TrialSpec(
        trial_id="bio_failure_contract",
        name="bio: failure envelope",
        agent_ref="bio.failure",
        assertions=(
            {"name": "code", "kind": "exact", "path": "code", "expected": "missing_reference"},
            {"name": "retryable", "kind": "exact", "path": "retryable", "expected": False},
        ),
    ),
)

CORE_ACTUALS = {
    "baseline_arbitration_case_decision": {
        "decision": "accept_main",
        "status": "closed",
        "audit_event": "arbitration.decided",
    },
    "baseline_claims_formal_gate": {
        "scope": "formal",
        "evidence_count": 1,
        "anchor_status": "current",
    },
    "baseline_hitl_review_transition": {
        "state": "accepted_main",
        "human_action": "approve",
        "audit_event": "hitl.transitioned",
    },
}

BIO_ACTUALS = {
    "bio_artifact_contract": {
        "artifact_id": "art_bio_001",
        "evidence_type": "bio_analysis",
        "source_tool": "scanpy",
        "tool_version": "1.10.0",
        "run_params": {"resolution": 0.8, "n_neighbors": 15},
        "run_logs_ref": "artifact://bio/art_bio_001/logs",
        "content_ref": "artifact://bio/art_bio_001/content",
        "audit_trace_ref": "artifact://bio/art_bio_001/audit",
    },
    "bio_failure_contract": {
        "code": "missing_reference",
        "message": "reference FASTA is missing",
        "retryable": False,
        "partial_artifacts": [],
        "audit_trace_ref": "artifact://bio/art_bio_001/audit",
    },
}


def all_trials() -> tuple[TrialSpec, ...]:
    return CORE_TRIALS + BIO_TRIALS
