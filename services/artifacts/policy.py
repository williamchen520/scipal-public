"""Storage-mode policy for outputs.

Default is classified. Ephemeral and private are opt-in; an accepted output
must never be ephemeral.
"""
from __future__ import annotations

MODES = {"ephemeral", "private", "classified"}
CLASSES = {"claim", "claim_signoff", "assessment", "code", "dataset", "other"}
STATES = {"draft", "accepted", "deprecated"}
SCOPES = {"working", "formal"}
RETENTION = {
    "ephemeral": "ephemeral",
    "private": "standard",
    "classified": "permanent",
}


def retention_for_mode(mode: str) -> str:
    if mode not in MODES:
        raise ValueError("storage_mode must be ephemeral/private/classified")
    return RETENTION[mode]


def validate_scope(scope: str) -> None:
    if scope not in SCOPES:
        raise ValueError("scope must be working/formal")


def validate(storage_mode: str, state: str, artifact_class: str) -> None:
    if storage_mode not in MODES:
        raise ValueError("storage_mode must be ephemeral/private/classified")
    if state not in STATES:
        raise ValueError("state must be draft/accepted/deprecated")
    if artifact_class not in CLASSES:
        raise ValueError("unsupported artifact_class")
    if storage_mode == "ephemeral" and state != "draft":
        raise ValueError("ephemeral outputs must stay draft; promote to private/classified first")
