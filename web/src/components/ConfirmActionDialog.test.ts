import { mount } from '@vue/test-utils';
import { describe, expect, it } from 'vitest';
import ConfirmActionDialog from './ConfirmActionDialog.vue';

describe('ConfirmActionDialog', () => {
  it('explains the consequence, recorded fields and visibility before confirmation', () => {
    const wrapper = mount(ConfirmActionDialog, {
      global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } },
      props: {
        open: true,
        title: '批准 ToolRelease',
        summary: '批准后该发布版本可被计划和运行引用。',
        objectLabel: 'ToolRelease',
        objectId: 'scanpy.qc@1.0.0',
        why: '这是正式发布前的确认。',
        recorded: ['你的身份与确认结果', 'ToolRelease ID 与版本', '确认时间'],
        visibility: '当前工作区内可见；具体查看权限仍由系统授权决定。',
        cancelEffect: '该 ToolRelease 保持 draft。',
        confirmLabel: '确认批准发布',
      },
    });

    expect(wrapper.get('[role="dialog"]').text()).toContain('批准 ToolRelease');
    expect(wrapper.text()).toContain('scanpy.qc@1.0.0');
    expect(wrapper.text()).toContain('你的身份与确认结果');
    expect(wrapper.text()).toContain('当前工作区内可见');
    expect(wrapper.text()).toContain('该 ToolRelease 保持 draft');
    expect(wrapper.find('.recorded').text()).toContain('确认时间');
  });

  it('only emits explicit cancel and confirm actions', async () => {
    const wrapper = mount(ConfirmActionDialog, {
      global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } },
      props: {
        open: true,
        title: '批准 TaskGraph',
        summary: '批准后可以进入运行。',
        why: '计划批准控制 run 是否可以开始。',
        visibility: '当前工作区内可见。',
        cancelEffect: '不会批准该计划。',
      },
    });

    const buttons = wrapper.findAll('button');
    expect(buttons.map((button) => button.text())).toEqual(['取消', '确认']);
    await buttons[0].trigger('click');
    await buttons[1].trigger('click');
    expect(wrapper.emitted('cancel')).toHaveLength(1);
    expect(wrapper.emitted('confirm')).toHaveLength(1);
    expect(wrapper.text().toLowerCase()).not.toContain('undo');
  });
});
