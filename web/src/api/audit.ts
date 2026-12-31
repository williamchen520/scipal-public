import { api } from './client';
import type { components } from './generated';

export type AuditEvent = components['schemas']['AuditEvent'];

export interface AuditStats {
  total: number;
  by_action: Array<{ action: string; n: number }>;
  by_actor: Array<{ actor_id: string; n: number }>;
  by_day: Array<{ day: string; n: number }>;
}

export interface AuditList {
  count: number;
  next_cursor?: string;
  events: AuditEvent[];
}

export interface AuditRole {
  workspace_id: string;
  role: string;
}

export const auditApi = {
  role: (workspaceId: string) =>
    api.get<AuditRole>(`/workspaces/${encodeURIComponent(workspaceId)}/role`),
  list: (params: { actor?: string; action?: string; since?: string; until?: string; limit?: number; cursor?: string } = {}) => {
    const query = new URLSearchParams();
    if (params.actor) query.set('actor', params.actor);
    if (params.action) query.set('action', params.action);
    if (params.since) query.set('since', params.since);
    if (params.until) query.set('until', params.until);
    query.set('limit', String(params.limit ?? 50));
    if (params.cursor) query.set('cursor', params.cursor);
    return api.get<AuditList>(`/audit?${query.toString()}`);
  },
  stats: (params: { actor?: string; action?: string; since?: string; until?: string } = {}) => {
    const query = new URLSearchParams({ format: 'stats' });
    if (params.actor) query.set('actor', params.actor);
    if (params.action) query.set('action', params.action);
    if (params.since) query.set('since', params.since);
    if (params.until) query.set('until', params.until);
    return api.get<AuditStats>(`/audit?${query.toString()}`);
  },
  exportUrl: (params: { actor?: string; action?: string; since?: string; until?: string } = {}) => {
    const query = new URLSearchParams({ format: 'csv' });
    if (params.actor) query.set('actor', params.actor);
    if (params.action) query.set('action', params.action);
    if (params.since) query.set('since', params.since);
    if (params.until) query.set('until', params.until);
    return `/api/audit?${query.toString()}`;
  },
};
