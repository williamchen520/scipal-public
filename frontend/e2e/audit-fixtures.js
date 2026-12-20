const approvals = [
  { approval_id: "appr_1", actor_id: "human_1", action: "tool.release.approve", target_type: "tool_release", target_id: "t1@1", scope: "workspace", signature_status: "valid", effective_state: "active", revocation_reason: "", expires_at: "2026-12-21T00:00:00+00:00", state: "active" },
  { approval_id: "appr_2", actor_id: "human_2", action: "tool.release.approve", target_type: "tool_release", target_id: "t1@1", scope: "workspace", signature_status: "valid", effective_state: "active", revocation_reason: "", expires_at: "2026-12-21T00:00:00+00:00", state: "active" },
  { approval_id: "appr_3", actor_id: "human_3", action: "tool.release.retire", target_type: "tool_release", target_id: "t2@1", scope: "workspace", signature_status: "valid", effective_state: "active", revocation_reason: "", expires_at: "2026-12-21T00:00:00+00:00", state: "active" },
  { approval_id: "appr_4", actor_id: "human_4", action: "tool.release.approve", target_type: "tool_release", target_id: "t3@1", scope: "workspace", signature_status: "valid", effective_state: "expired", revocation_reason: "", expires_at: "2026-12-19T00:00:00+00:00", state: "expired" },
  { approval_id: "appr_5", actor_id: "human_5", action: "tool.release.approve", target_type: "tool_release", target_id: "t4@1", scope: "workspace", signature_status: "valid", effective_state: "expired", revocation_reason: "", expires_at: "2026-12-19T00:00:00+00:00", state: "expired" },
  { approval_id: "appr_6", actor_id: "human_6", action: "tool.release.retire", target_type: "tool_release", target_id: "t5@1", scope: "workspace", signature_status: "valid", effective_state: "revoked", revocation_reason: "retired", expires_at: "2026-12-21T00:00:00+00:00", state: "revoked" },
];

module.exports = {
  libraries: { libraries: [{ library_id: "lib_e2e", units: 1 }] },
  codeTree: { files: [{ path: "pkg/mod.py" }] },
  adjudications: { adjudications: [] },
  conflicts: { conflicts: [] },
  queue: { events: [] },
  report: {
    workspace_id: "ws_e2e",
    audit_chain: { ok: true },
    gate_counts: { PASS: 2 },
    recent: {
      runs: [
        { run_id: "run_1", status: "completed", tool_id: "t1", tool_version: "1", validation_tier: "L1", parameter_stale_status: "fresh", parameter_memory: [{ parameter_name: "alpha", memories: [{ memory_id: "mem_1", value: 1, outcome: "success", dataset_id: "d1", created_at: "2026-12-20T00:00:00Z" }] }], created_at: "2026-12-20T00:00:00Z" },
        { run_id: "run_2", status: "running", tool_id: "t2", tool_version: "1", validation_tier: "L1", parameter_stale_status: "stale", parameter_memory: [], created_at: "2026-12-20T00:00:00Z" },
      ],
      approvals,
      code_derivations: [],
      tool_releases: [],
      audit_events: [{ created_at: "2026-12-20T00:00:00Z", action: "human.approval.used", aggregate_type: "human_approval", aggregate_id: "appr_1", actor_id: "human_1", result: "used", gate_status: "PASS", approval_id: "appr_1", run_id: "run_1", checkpoint_id: "cp_1" }],
      parameter_memories: [
        { memory_id: "mem_1", tool_id: "t1", tool_version: "1", parameter_name: "alpha", value: 1, dataset_id: "d1", outcome: "success", status: "active", reason: "", expires_at: "2026-12-21T00:00:00Z", created_at: "2026-12-20T00:00:00Z" },
        { memory_id: "mem_2", tool_id: "t2", tool_version: "1", parameter_name: "beta", value: 2, dataset_id: "d2", outcome: "success", status: "expired", reason: "ttl", expires_at: "2026-12-19T00:00:00Z", created_at: "2026-12-20T00:00:00Z" },
      ],
    },
  },
};
