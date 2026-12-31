<script setup lang="ts">
import { computed } from 'vue';
import { useSessionStore } from '../stores/session';

const session = useSessionStore();
const currentScope = computed(() => {
  if (!session.user) return '当前会话';
  const user = session.user.display_name || session.user.username || session.user.user_id;
  const workspace = session.user.workspace_id || '—';
  return `${user} · 工作区 ${workspace}`;
});
</script>

<template>
  <section class="trust-page">
    <header class="trust-head">
      <p class="eyebrow">记录与可见性</p>
      <h1>信任中心</h1>
      <p class="muted">
        这里说明系统中会记录什么、谁会看到、保留多久，以及如何导出或纠正。
        本页是说明界面，不改变任何权限；实际可见范围始终由后端授权决定。
      </p>
      <p class="scope"><strong>当前范围：</strong>{{ currentScope }}</p>
    </header>

    <div class="trust-grid">
      <section class="trust-card">
        <h2>记录什么</h2>
        <ul>
          <li>对象状态变化：创建、修改、批准、签署、提交、导出等业务动作。</li>
          <li>操作身份、工作区、动作、对象与版本、结果和时间。</li>
          <li>来源与证据引用、前后状态和必要的审计关联信息。</li>
          <li>高风险操作的确认结果和对应的来源记录。</li>
        </ul>
        <p class="note">
          当前前端没有接入页面分析或行为遥测 SDK；不记录用于用户画像的鼠标、键盘或停留时长。
          部署环境的必要访问日志可能另行保留。
        </p>
      </section>

      <section class="trust-card">
        <h2>谁会看到</h2>
        <table>
          <thead>
            <tr><th>角色</th><th>可见范围</th></tr>
          </thead>
          <tbody>
            <tr><td>个人 owner</td><td>自己的操作记录</td></tr>
            <tr><td>工作区成员</td><td>自己的记录，以及自己有权读取对象的来源记录</td></tr>
            <tr><td>工作区 owner / pi</td><td>本工作区审计与授权范围内的导出</td></tr>
            <tr><td>平台 / 安全管理员</td><td>仅在有明确平台级授权时访问跨工作区审计</td></tr>
          </tbody>
        </table>
        <p class="note">
          查看、筛选和导出都受后端授权控制；只隐藏入口不会成为权限边界。
        </p>
      </section>

      <section class="trust-card">
        <h2>保留与删除</h2>
        <ul>
          <li>研究证据和正式审批记录跟随对象生命周期，不能通过普通 UI 直接删除。</li>
          <li>安全或访问日志按部署的独立策略保留；调试日志不应替代正式审计证据。</li>
          <li>历史记录不会被静默改写；纠正应通过新的操作或后续更正流程记录。</li>
          <li>具体保留期限由部署和研究/法律要求确定；当前不提供“删除全部记录”的一键承诺。</li>
        </ul>
      </section>

      <section class="trust-card">
        <h2>导出与纠正</h2>
        <ul>
          <li>在“我的操作记录”中可导出个人范围内的记录。</li>
          <li>工作区 owner / pi 可按授权导出工作区范围内的记录。</li>
          <li>导出范围和 actor 筛选由后端再次校验，不能通过修改前端参数越权。</li>
          <li>审计历史不可直接编辑；如果对象记录有误，应修正对象并留下新的来源记录。</li>
        </ul>
        <div class="trust-actions">
          <RouterLink class="btn" to="/audit">打开我的操作记录</RouterLink>
        </div>
      </section>
    </div>

    <section class="trust-footer">
      <h2>当前确认面板</h2>
      <p class="muted">
        每次需要你确认的高风险动作，都会说明对象、原因、将记录的内容和可见范围；
        这些说明与本页使用同一套可见性模型。
      </p>
    </section>
  </section>
</template>

<style scoped>
.trust-page { display: grid; gap: 14px; }
.trust-head { background: #fff; border: 1px solid var(--line); border-radius: 10px; padding: 18px; }
.eyebrow { margin: 0 0 4px; color: var(--accent); font-size: 12px; font-weight: 700; letter-spacing: .04em; }
h1 { margin: 0 0 8px; font-size: 24px; }
h2 { margin: 0 0 10px; font-size: 16px; }
.muted { color: var(--muted); font-size: 13px; line-height: 1.6; }
.scope { margin: 10px 0 0; font-size: 14px; }
.trust-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }
.trust-card { background: #fff; border: 1px solid var(--line); border-radius: 10px; padding: 16px; min-width: 0; }
.trust-card ul { margin: 0; padding-left: 18px; display: grid; gap: 7px; font-size: 13px; line-height: 1.55; }
.trust-card table { width: 100%; border-collapse: collapse; font-size: 13px; }
.trust-card th, .trust-card td { padding: 8px 6px; text-align: left; border-bottom: 1px solid var(--line); vertical-align: top; }
.trust-card th { color: var(--muted); font-size: 12px; font-weight: 600; }
.note { margin: 12px 0 0; padding: 9px 10px; background: #f8fafc; border: 1px solid var(--line); border-radius: 6px; font-size: 12px; line-height: 1.55; color: var(--muted); }
.trust-actions { margin-top: 12px; }
.trust-footer { background: #fff; border: 1px solid var(--line); border-radius: 10px; padding: 16px; }
@media (max-width: 800px) { .trust-grid { grid-template-columns: 1fr; } }
</style>
