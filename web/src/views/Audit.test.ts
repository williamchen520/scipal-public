import { mount, flushPromises } from '@vue/test-utils';
import { createPinia, setActivePinia } from 'pinia';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { auditApi } from '../api/audit';
import { useSessionStore } from '../stores/session';
import Audit from './Audit.vue';

function mountAudit(role: string) {
  const pinia = createPinia();
  setActivePinia(pinia);
  const session = useSessionStore();
  session.user = {
    user_id: 'u1',
    username: 'alice',
    display_name: 'Alice',
    workspace_id: 'ws1',
    workspaces: [],
  };
  vi.spyOn(auditApi, 'role').mockResolvedValue({ workspace_id: 'ws1', role });
  vi.spyOn(auditApi, 'stats').mockResolvedValue({
    total: 0,
    by_action: [],
    by_actor: [],
    by_day: [],
  });
  vi.spyOn(auditApi, 'list').mockResolvedValue({ count: 0, events: [] });
  return mount(Audit, {
    global: {
      plugins: [pinia],
      stubs: { RouterLink: { template: '<a><slot /></a>' } },
    },
  });
}

describe('Audit scope view', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('shows workspace audit and actor filtering for owner', async () => {
    const wrapper = mountAudit('owner');
    await flushPromises();
    expect(wrapper.text()).toContain('工作区审计');
    expect(wrapper.text()).toContain('我的操作记录');
    expect(wrapper.find('input[placeholder="user id"]').exists()).toBe(true);
    expect(wrapper.text()).toContain('导出工作区记录');
  });

  it('forces a member to personal records and hides actor filtering', async () => {
    const wrapper = mountAudit('member');
    await flushPromises();
    expect(wrapper.text()).toContain('我的操作记录');
    expect(wrapper.text()).not.toContain('工作区审计');
    expect(wrapper.find('input[placeholder="user id"]').exists()).toBe(false);
    expect(wrapper.text()).toContain('导出我的记录');
    expect(auditApi.list).toHaveBeenCalledWith(expect.objectContaining({ actor: 'u1' }));
  });
});
