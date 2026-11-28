# Changelog

## Unreleased

### Added

- Artifact manifest with `ephemeral` / `private` / `classified` storage modes;
  accepted artifacts cannot be ephemeral.
- Independent `scipal_artifacts.artifact_payloads` store with sha256/idempotency.
- Append-only `agent_task_decisions` history independent of trace retention.
- Sandbox provenance: proposal/image/artifact hashes plus code source metadata.
- Guard vocabulary manifest with source hashes, tiers, and explicit approval status.
- H1 version binding: candidate/claim `based_on_version` with append-only version history.
- Working/formal scope with formal gate; working claims/artifacts cannot be accepted.
- Formal gate blocks unresolved H5 arbitration tickets; conflicting evidence auto-opens a pending ticket on first accept.
- Artifact publication gate for formal citation; working artifacts cannot produce a citation record.
- Publication re-verifies payload sha256, accepted formal sources, and frozen source claim hashes.
- Formal scope/promote/accept require a human action token; DSH MCP cannot self-promote.


All notable user-facing changes are recorded here. Internal-only refactors may
be omitted.

## v0.1.5-research-preview — 2026-11-24

### Fixed

- Tenant `claims` path (`lib_ws_default.claim_card_evidence`) now has
  `corpus_snapshot_id` via migration 064, so real `add_evidence` no longer
  fails with `UndefinedColumn`.

## v0.1.4-research-preview — 2026-11-24

### Added

- S7 single-user hypothesis workbench: hypotheses, versions, mechanisms,
  candidate collection, human review, promote, personal assessment, coverage.
- `scipal-hypothesis` MCP server and `/api/hypotheses*` panel API.
- S4 per-hypothesis evidence view over linked claims.
- B7 independent trace DB writer, query CLI, and retention job.
- DSH version lock, bridge contract, and 9-server MCP bridge smoke.

### Fixed

- S2 stale evidence re-anchor by exact quote (11/18 repaired; 7 remain stale).
- Off-topic candidate suppression by query-term overlap and per-paper cap.
- Relation proposal handles Unicode hyphens and only updates `proposed` rows.
- README / architecture / route counts and SDD release-gate documentation.

### Known limits

- S8 ontology aligner remains deferred.
- S9 is still on-demand collection, not a complete automatic loop.
- 7 evidence rows remain unresolved.
- `evidence_level` and `truth_score` remain `not_available`.
- DSH is nightly; use the version lock and bridge smoke before upgrading.

## v0.1.3-research-preview — 2026-11-20

Executable contracts, runtime contract check, app factory. See
[`docs/releases/v0.1.3.md`](docs/releases/v0.1.3.md).
