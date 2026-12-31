import { mount } from '@vue/test-utils';
import { createPinia, setActivePinia } from 'pinia';
import { describe, expect, it } from 'vitest';
import { useSessionStore } from '../stores/session';
import TrustCenter from './TrustCenter.vue';

function mountTrustCenter() {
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
  return mount(TrustCenter, {
    global: {
      plugins: [pinia],
      stubs: {
        RouterLink: { template: '<a><slot /></a>' },
      },
    },
  });
}

describe('TrustCenter', () => {
  it('shows recording, visibility and retention explanations', () => {
    const wrapper = mountTrustCenter();
    const text = wrapper.text();
    expect(text).toContain('信任中心');
    expect(text).toContain('当前范围');
    expect(text).toContain('Alice · 工作区 ws1');
    expect(text).toContain('谁会看到');
    expect(text).toContain('工作区 owner / pi');
    expect(text).toContain('保留与删除');
    expect(text).toContain('导出与纠正');
  });

  it('distinguishes business audit from behavioral telemetry', () => {
    const wrapper = mountTrustCenter();
    expect(wrapper.text()).toContain('当前前端没有接入页面分析或行为遥测 SDK');
    expect(wrapper.text()).toContain('不记录用于用户画像的鼠标、键盘或停留时长');
  });
});
