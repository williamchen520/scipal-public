import { defineStore } from 'pinia';
import { api } from '../api/client';
import type { CurrentUser } from '../api/types';

export const useSessionStore = defineStore('session', {
  state: () => ({
    user: null as CurrentUser | null,
    loading: true,
    checked: false,
  }),
  getters: {
    authenticated: (state) => Boolean(state.user?.user_id),
  },
  actions: {
    async ensure(): Promise<void> {
      if (this.checked) return;
      this.loading = true;
      try {
        this.user = await api.get<CurrentUser>('/auth/me');
      } catch {
        this.user = null;
      } finally {
        this.loading = false;
        this.checked = true;
      }
    },
    async login(username: string, password: string): Promise<void> {
      await api.post<{ user: CurrentUser }>('/auth/login', { username, password });
      this.checked = false;
      await this.ensure();
    },
    async logout(): Promise<void> {
      await api.post('/auth/logout', {});
      this.user = null;
      this.checked = true;
    },
  },
});
