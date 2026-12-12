import { api } from './client';
import type { components } from './generated';

export type QaAnswer = components['schemas']['QaAnswer'];
export type QaCitation = components['schemas']['QaCitation'];
export type TaskStatus = components['schemas']['TaskStatus'];

export const qaApi = {
  ask: (question: string, paperId = '') =>
    api.post<{ task_id: string }>('/qa/ask_async', {
      question,
      ...(paperId ? { paper_id: paperId } : {}),
    }),
  status: (taskId: string) => api.get<TaskStatus>(`/review/task/${encodeURIComponent(taskId)}`),
};
