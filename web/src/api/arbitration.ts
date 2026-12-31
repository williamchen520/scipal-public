import { api } from './client';
import type { components } from './generated';

export type ArbitrationTicket = components['schemas']['ArbitrationTicket'];
export type ArbitrationDetail = components['schemas']['ArbitrationDetail'];

export const arbitrationApi = {
  list: () => api.get<{ tickets: ArbitrationTicket[] }>('/arbitration/tickets'),
  get: (claimId: string) => api.get<ArbitrationDetail>(`/arbitration/tickets/${encodeURIComponent(claimId)}`),
  act: (claimId: string, action: string, reason: string) =>
    api.post<{ state: string; applied: boolean }>(
      `/arbitration/tickets/${encodeURIComponent(claimId)}/action`,
      { action, reason },
    ),
};
