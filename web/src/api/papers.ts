import { api } from './client';
import type { Paper, PaperList } from './types';

export const papersApi = {
  list: () => api.get<PaperList>('/papers'),
  get: (paperId: string) => api.get<Paper>(`/papers/${encodeURIComponent(paperId)}`),
  remove: (paperId: string) => api.delete<{ deleted: string }>(`/papers/${encodeURIComponent(paperId)}`),
  pdfUrl: (paperId: string) => `/api/papers/${encodeURIComponent(paperId)}/pdf`,
};
