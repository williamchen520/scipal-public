import { api } from './client';
import type { components } from './generated';

export type AuditEvent = components['schemas']['AuditEvent'];

export interface AuditList {
  count: number;
  events: AuditEvent[];
}

export const auditApi = {
  list: (params: { actor?: string; action?: string; since?: string; until?: string; limit?: number } = {}) => {
    const query = new URLSearchParams();
    if (params.actor) query.set('actor', params.actor);
    if (params.action) query.set('action', params.action);
    if (params.since) query.set('since', params.since);
    if (params.until) query.set('until', params.until);
    query.set('limit', String(params.limit ?? 50));
    return api.get<AuditList>(`/audit?${query.toString()}`);
  },
};
