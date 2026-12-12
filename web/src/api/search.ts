import { api } from './client';
import type { components } from './generated';

export type SearchPaper = components['schemas']['SearchPaper'];
export type SearchResult = components['schemas']['SearchResult'];

export const searchApi = {
  hybrid: (q: string, topK = 20, useOnline = false) => {
    const query = new URLSearchParams({ q, top_k: String(topK), use_online: useOnline ? '1' : '0' });
    return api.get<SearchResult>(`/search/hybrid?${query.toString()}`);
  },
};
