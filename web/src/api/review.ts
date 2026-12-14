import { api } from './client';
import type { components } from './generated';

export type ReviewResult = components['schemas']['ReviewResult'];

export interface ReviewTask {
  task_id?: string;
  status?: string;
  progress_text?: string;
  result?: ReviewResult;
  error?: string;
}

export const reviewApi = {
  generate: (payload: {
    topic: string;
    max_papers?: number;
    review_type?: string;
    language?: string;
    citation_style?: string;
  }) => api.post<{ task_id: string }>('/review/generate_async', payload),
  status: (taskId: string) => api.get<ReviewTask>(`/review/task/${encodeURIComponent(taskId)}`),
  cancel: (taskId: string) => api.post<{ success: boolean }>(`/review/cancel/${encodeURIComponent(taskId)}`, {}),
};
