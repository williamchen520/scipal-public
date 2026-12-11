import { api } from './client';
import type { Paper, PaperList } from './types';

export interface PaperListParams {
  q?: string;
  license?: string;
  retracted?: string;
  limit?: number;
  offset?: number;
}

export const papersApi = {
  list: (params: PaperListParams = {}) => {
    const query = new URLSearchParams();
    if (params.q) query.set('q', params.q);
    if (params.license) query.set('license', params.license);
    if (params.retracted) query.set('retracted', params.retracted);
    query.set('limit', String(params.limit ?? 50));
    query.set('offset', String(params.offset ?? 0));
    return api.get<PaperList>(`/papers?${query.toString()}`);
  },
  get: (paperId: string) => api.get<Paper>(`/papers/${encodeURIComponent(paperId)}`),
  remove: (paperId: string) => api.delete<{ deleted: string }>(`/papers/${encodeURIComponent(paperId)}`),
  pdfUrl: (paperId: string) => `/api/papers/${encodeURIComponent(paperId)}/pdf`,
};
