import { api } from './client';

export interface BioCase {
  case_id: string;
  title: string;
  objective: string;
  assay: string;
  organism: string;
  data_class: string;
  context?: Record<string, unknown>;
  status: string;
  mode?: string;
  created_by?: string;
  created_at?: string;
  updated_at?: string;
}

export interface BioTaskGraphNode {
  node_id: string;
  kind?: string;
  tool_release_id?: string;
  parameters?: Record<string, unknown>;
  gate?: string;
}

export interface BioTaskGraph {
  task_graph_id: string;
  case_id: string;
  version: number;
  plan_hash: string;
  status: string;
  graph?: { nodes?: BioTaskGraphNode[]; edges?: Array<{ from: string; to: string; type?: string }> };
  approved_by?: string;
  approved_at?: string;
  created_at?: string;
}

export interface BioRun {
  run_id: string;
  case_id?: string;
  task_graph_id?: string;
  run_version?: number;
  status: string;
  tool_id?: string;
  tool_version?: string;
  tool_release_id?: string;
  plan_hash?: string;
  site_id?: string;
  metrics_json?: string | Record<string, unknown>;
  artifact_refs?: Array<Record<string, unknown>>;
  planned_json?: string | Record<string, unknown>;
  actual_json?: string | Record<string, unknown>;
  error_code?: string;
  error_message?: string;
  events?: Array<Record<string, unknown>>;
  created_at?: string;
  started_at?: string;
  finished_at?: string;
}

export interface BioReport {
  report_id: string;
  case_id: string;
  revision: number;
  status: string;
  sections?: Record<string, string>;
  run_ids?: string[];
  artifact_refs?: Array<Record<string, unknown>>;
  evidence_refs?: Array<Record<string, unknown>>;
  human_signoff?: string;
  created_at?: string;
}

export interface BioReview {
  review_id: string;
  subject_type: string;
  subject_id: string;
  reviewer_type: string;
  verdict: string;
  risks?: string[];
  next_action?: string;
  created_at?: string;
}

export interface BioArtifact {
  artifact_id?: string;
  sha256?: string;
  media_type?: string;
  role?: string;
}

export interface BioObservation {
  observation_id: string;
  run_id: string;
  sequence: number;
  state: string;
  counts?: Record<string, number>;
  progress?: Record<string, unknown>;
  observed_at?: string;
}

export interface BioSite {
  site_id: string;
  kind: string;
  runner_kind: string;
  trust_zone?: string;
  status: string;
  allowed_data_classes?: string[];
  allowed_tool_ids?: string[];
  data_mounts?: unknown[];
  capabilities?: unknown[];
  egress_policy?: string;
}

export interface BioDataAsset {
  data_asset_id: string;
  site_id: string;
  path?: string;
  data_class: string;
  sha256?: string;
  assay?: string;
  organism?: string;
  status?: string;
  governance?: Record<string, unknown>;
}

export interface BioCodeWorkspace {
  code_workspace_id: string;
  base_snapshot_id: string;
  base_tool_release?: string;
  workspace_path: string;
  status: string;
  created_by?: string;
  created_at?: string;
}

export interface BioDerivation {
  derivation_id: string;
  code_workspace_id: string;
  base_snapshot_id: string;
  base_tool_release?: string;
  patch_hash: string;
  patch?: string;
  tests?: unknown[];
  test_status: string;
  sbom?: Record<string, unknown>;
  notes?: string;
  status: string;
  created_at?: string;
}

export interface BioToolRelease {
  tool_id: string;
  version: string;
  name?: string;
  release_status: string;
  status: string;
  source_snapshot_id?: string;
  derivation_id?: string;
  license?: string;
  image_digest?: string;
  approved_by?: string;
  approved_at?: string;
}

export interface BioDecisionTrace {
  trace_id: string;
  case_id: string;
  actor?: string;
  decision_type?: string;
  subject_id?: string;
  rationale?: string;
  created_at?: string;
}

export interface BioModePolicy {
  case_id?: string;
  mode: string;
  label: string;
  description: string;
  gates: string[];
  agent_may_approve: boolean;
}

export interface BioReadinessCheck {
  id: string;
  ok: boolean;
  detail?: unknown;
}

export interface BioReadiness {
  workspace_id: string;
  generated_at: string;
  status: string;
  checks: BioReadinessCheck[];
  blockers: string[];
  known_limits: Array<Record<string, unknown>>;
  external_requirements: Array<Record<string, unknown>>;
  counts: Record<string, number>;
}

export interface BioIncident {
  incident_id: string;
  run_id?: string;
  case_id?: string;
  status: string;
  error_code?: string;
  error_class?: string;
  message?: string;
  simulation?: boolean;
  retryable?: boolean;
  attempt?: number;
  created_at?: string;
}

export interface BioRepair {
  repair_id: string;
  incident_id: string;
  status: string;
  repair_type?: string;
  diagnosis?: string;
  resume_from_checkpoint?: string;
  created_at?: string;
}

export interface BioAuditReport {
  generated_at: string;
  readiness: BioReadiness;
  counts: Record<string, number>;
  recent: {
    tool_contracts?: Array<Record<string, unknown>>;
    validations?: Array<Record<string, unknown>>;
    incidents?: BioIncident[];
    repairs?: BioRepair[];
    runs?: Array<Record<string, unknown>>;
  };
}

export const bioApi = {
  listCases: () => api.get<{ cases: BioCase[] }>('/bio/cases'),
  getCase: (caseId: string) => api.get<BioCase>(`/bio/cases/${encodeURIComponent(caseId)}`),
  getCaseMode: (caseId: string) => api.get<BioModePolicy>(`/bio/cases/${encodeURIComponent(caseId)}/mode`),
  setCaseMode: (caseId: string, mode: string, rationale = '') =>
    api.post<BioModePolicy & { decision_trace?: Record<string, unknown> }>(`/bio/cases/${encodeURIComponent(caseId)}/mode`, { mode, rationale }),
  createCase: (payload: { title: string; objective?: string; assay?: string; organism?: string; data_class?: string }) =>
    api.post<BioCase>('/bio/cases', payload),
  listTaskGraphs: (caseId: string) =>
    api.get<{ task_graphs: BioTaskGraph[] }>(`/bio/cases/${encodeURIComponent(caseId)}/task-graphs`),
  createTaskGraph: (caseId: string, payload: { graph: unknown }) =>
    api.post<BioTaskGraph>(`/bio/cases/${encodeURIComponent(caseId)}/task-graphs`, payload),
  getTaskGraph: (taskGraphId: string) =>
    api.get<BioTaskGraph>(`/bio/task-graphs/${encodeURIComponent(taskGraphId)}`),
  approveTaskGraph: (taskGraphId: string) =>
    api.post<BioTaskGraph>(`/bio/task-graphs/${encodeURIComponent(taskGraphId)}/approve`, {}),
  listRuns: (caseId: string) =>
    api.get<{ runs: BioRun[] }>(`/bio/cases/${encodeURIComponent(caseId)}/runs`),
  listReports: (caseId: string) =>
    api.get<{ reports: BioReport[] }>(`/bio/cases/${encodeURIComponent(caseId)}/reports`),
  getReport: (reportId: string) =>
    api.get<BioReport>(`/bio/reports/${encodeURIComponent(reportId)}`),
  createReport: (payload: { case_id: string; sections?: Record<string, string>; run_ids?: string[] }) =>
    api.post<BioReport>('/bio/reports', payload),
  listReportReviews: (reportId: string) =>
    api.get<{ reviews: BioReview[] }>(`/bio/reports/${encodeURIComponent(reportId)}/reviews`),
  reviewReport: (reportId: string, payload: { verdict: string; next_action?: string; risks?: string[] }) =>
    api.post<{ report: BioReport; review: BioReview }>(`/bio/reports/${encodeURIComponent(reportId)}/review`, payload),
  signoffReport: (reportId: string) =>
    api.post<BioReport>(`/bio/reports/${encodeURIComponent(reportId)}/signoff`, {}),
  listReviews: (caseId: string) =>
    api.get<{ reviews: BioReview[] }>(`/bio/cases/${encodeURIComponent(caseId)}/reviews`),
  listDecisionTraces: (caseId: string) =>
    api.get<{ decision_traces: BioDecisionTrace[] }>(`/bio/cases/${encodeURIComponent(caseId)}/decision-traces`),
  getRun: (runId: string) => api.get<BioRun>(`/bio/runs/${encodeURIComponent(runId)}`),
  listObservations: (runId: string) =>
    api.get<{ observations: BioObservation[] }>(`/bio/runs/${encodeURIComponent(runId)}/observations`),
  listRunArtifacts: (runId: string) =>
    api.get<{ artifacts: Array<Record<string, unknown>> }>(`/bio/runs/${encodeURIComponent(runId)}/artifacts`),
  listRunReviews: (runId: string) =>
    api.get<{ reviews: BioReview[] }>(`/bio/runs/${encodeURIComponent(runId)}/reviews`),
  createRunReview: (runId: string, payload: { verdict: string; next_action?: string; risks?: string[] }) =>
    api.post<BioReview>(`/bio/runs/${encodeURIComponent(runId)}/reviews`, payload),
  attachComputedEvidence: (runId: string, payload: Record<string, unknown>) =>
    api.post<Record<string, unknown>>(`/bio/runs/${encodeURIComponent(runId)}/computed-evidence`, payload),
  listToolReleases: () => api.get<{ tool_releases: BioToolRelease[] }>('/bio/tool-releases'),
  listSites: () => api.get<{ sites: BioSite[] }>('/bio/sites'),
  createSite: (payload: Record<string, unknown>) => api.post<BioSite>('/bio/sites', payload),
  listDataAssets: () => api.get<{ data_assets: BioDataAsset[] }>('/bio/data-assets'),
  createDataAsset: (payload: Record<string, unknown>) => api.post<BioDataAsset>('/bio/data-assets', payload),
  listCodeWorkspaces: () => api.get<{ code_workspaces: BioCodeWorkspace[] }>('/bio/code-workspaces'),
  createCodeWorkspace: (payload: { base_snapshot_id: string; base_tool_release?: string }) =>
    api.post<BioCodeWorkspace>('/bio/code-workspaces', payload),
  listDerivations: (codeWorkspaceId: string) =>
    api.get<{ derivations: BioDerivation[] }>(`/bio/code-workspaces/${encodeURIComponent(codeWorkspaceId)}/derivations`),
  createDerivation: (codeWorkspaceId: string, payload: Record<string, unknown>) =>
    api.post<BioDerivation>(`/bio/code-workspaces/${encodeURIComponent(codeWorkspaceId)}/derivations`, payload),
  createToolRelease: (payload: Record<string, unknown>) =>
    api.post<BioToolRelease>('/bio/tool-releases', payload),
  approveToolRelease: (toolId: string, version: string) =>
    api.post<BioToolRelease>(`/bio/tool-releases/${encodeURIComponent(toolId)}/${encodeURIComponent(version)}/approve`, {}),
  recordCodeReviewDecision: (payload: Record<string, unknown>) =>
    api.post<{ event_id: string; persisted_to_audit_chain: boolean }>('/code/review-decisions', payload),
  listIncidents: (status = '') =>
    api.get<{ incidents: BioIncident[] }>(`/bio/incidents${status ? `?status=${encodeURIComponent(status)}` : ''}`),
  getIncident: (incidentId: string) =>
    api.get<BioIncident>(`/bio/incidents/${encodeURIComponent(incidentId)}`),
  listIncidentRepairs: (incidentId: string) =>
    api.get<{ repairs: BioRepair[] }>(`/bio/incidents/${encodeURIComponent(incidentId)}/repairs`),
  getPlatformReadiness: () => api.get<BioReadiness>('/bio/platform/readiness'),
  getPlatformAuditReport: (limit = 20) =>
    api.get<BioAuditReport>(`/bio/platform/audit-report?limit=${encodeURIComponent(limit)}`),
};
