import { api } from './client';
import type { components } from './generated';

export type AuditEvent = components['schemas']['AuditEvent'];

export interface AuditList {
  count: number;
  offset?: number;
  events: AuditEvent[];
}

export const auditApi = {
  list: (params: { actor?: string; action?: string; since?: string; until?: string; limit?: number; offset?: number } = {}) => {
    const query = new URLSearchParams();
    if (params.actor) query.set('actor', params.actor);
    if (params.action) query.set('action', params.action);
    if (params.since) query.set('since', params.since);
    if (params.until) query.set('until', params.until);
    query.set('limit', String(params.limit ?? 50));
    query.set('offset', String(params.offset ?? 0));
    return api.get<AuditList>(`/audit?${query.toString()}`);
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
