import { api } from './client';

export interface ProjectQuota {
  project_id: string;
  max_queued: number;
  max_running: number;
  priority: number;
  task_type_limits: Record<string, number>;
  updated_by?: string;
}

export interface ProjectQuotaUsage {
  queued: number;
  running: number;
  running_by_type: Record<string, number>;
}

export interface ProjectQuotaSnapshot {
  available: boolean;
  configured?: boolean;
  quota?: ProjectQuota;
  usage?: ProjectQuotaUsage;
}

export interface Project {
  project_id: string;
  workspace_id?: string;
  owner_user_id?: string;
  name: string;
  description?: string;
  status?: string;
  created_at?: string;
  updated_at?: string;
  quota?: ProjectQuotaSnapshot;
}

export const projectsApi = {
  list: () => api.get<{ projects: Project[] }>('/projects?include_quota=1'),
  get: (projectId: string) =>
    api.get<Project>(`/projects/${encodeURIComponent(projectId)}?include_quota=1`),
};
