<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { auditApi, type AuditEvent, type AuditStats } from '../api/audit';
import AuditTrend from '../components/AuditTrend.vue';
import { useSessionStore } from '../stores/session';

const session = useSessionStore();
const role = ref('');
const view = ref<'personal' | 'workspace'>('personal');
const isAuditAdmin = computed(() => ['owner', 'pi'].includes(role.value));
const effectiveActor = computed(() => (
  view.value === 'workspace' && isAuditAdmin.value
    ? actor.value
    : (session.user?.user_id || '')
));
const events = ref<AuditEvent[]>([]);
const actor = ref('');
const action = ref('');
const since = ref('');
const until = ref('');
const limit = ref(50);
const cursor = ref('');
const history = ref<string[]>([]);
const nextCursor = ref('');
const stats = ref<AuditStats | null>(null);
const loading = ref(false);
const error = ref('');

async function search() {
  cursor.value = '';
  history.value = [];
  await load();
}

async function nextPage() {
  if (!nextCursor.value) return;
  history.value.push(cursor.value);
  cursor.value = nextCursor.value;
  await load();
}

async function prevPage() {
  if (!history.value.length) return;
  cursor.value = history.value.pop() || '';
  await load();
}

async function load() {
  loading.value = true;
  error.value = '';
  try {
    const scopedActor = effectiveActor.value;
    stats.value = await auditApi.stats({ actor: scopedActor, action: action.value, since: since.value, until: until.value });
    const page = await auditApi.list({
      actor: scopedActor,
      action: action.value,
      since: since.value,
      until: until.value,
      limit: Number(limit.value) || 50,
      cursor: cursor.value,
    });
    events.value = page.events || [];
    nextCursor.value = page.next_cursor || '';
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  } finally {
    loading.value = false;
  }
}

async function loadRole() {
  const workspaceId = session.user?.workspace_id || '';
  if (!workspaceId) return;
  try {
    const result = await auditApi.role(workspaceId);
    role.value = result.role || '';
    if (isAuditAdmin.value) {
      view.value = 'workspace';
    }
  } catch {
    role.value = '';
  }
}

async function switchView(next: 'personal' | 'workspace') {
  if (!isAuditAdmin.value || view.value === next) return;
  view.value = next;
  await search();
}

onMounted(async () => {
  await loadRole();
  await load();
});
</script>

<template>
  <section>
    <div v-if="isAuditAdmin" class="view-tabs">
      <button class="btn" :class="{ active: view === 'workspace' }" @click="switchView('workspace')">工作区审计</button>
      <button class="btn" :class="{ active: view === 'personal' }" @click="switchView('personal')">我的操作记录</button>
    </div>
    <h1>{{ view === 'workspace' ? '工作区审计' : '我的操作记录' }}</h1>
    <p class="muted">
      {{ view === 'workspace'
        ? '工作区内的操作与来源记录；查看和导出范围由系统授权决定。'
        : '只显示你自己的操作与来源记录。' }}
      <RouterLink to="/trust">了解记录与可见性</RouterLink>
    </p>
    <form class="filters" @submit.prevent="search">
      <label v-if="view === 'workspace'">操作者<input v-model="actor" placeholder="user id" /></label>
      <label>动作<input v-model="action" placeholder="delete" /></label>
      <label>开始<input v-model="since" type="date" /></label>
      <label>结束<input v-model="until" type="date" /></label>
      <label>数量<input v-model.number="limit" type="number" min="1" max="200" /></label>
      <button class="btn" :disabled="loading">{{ loading ? '查询中…' : '查询' }}</button>
      <a class="btn" :href="auditApi.exportUrl({ actor: effectiveActor, action, since, until })">
        {{ view === 'workspace' ? '导出工作区记录' : '导出我的记录' }}
      </a>
    </form>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <div v-if="stats" class="stats">
      <span>总数 {{ stats.total }}</span>
      <span v-for="item in stats.by_action || []" :key="`a-${item.action}`">{{ item.action }}: {{ item.n }}</span>
      <span v-for="item in stats.by_actor || []" :key="`u-${item.actor_id}`">{{ item.actor_id }}: {{ item.n }}</span>
    </div>
    <AuditTrend v-if="stats?.by_day?.length" :days="stats.by_day" />
    <p v-if="loading" class="muted" aria-live="polite">加载中…</p>
    <p v-else-if="events.length === 0" class="muted">
      {{ view === 'workspace' ? '没有匹配的工作区审计记录。' : '没有匹配的操作记录。' }}
    </p>
    <div v-else class="table-wrap">
    <table class="audit-table">
      <caption class="sr-only">{{ view === 'workspace' ? '工作区审计列表' : '我的操作记录列表' }}</caption>
      <thead>
        <tr><th scope="col">时间</th><th scope="col">动作</th><th scope="col">操作者</th><th scope="col">对象</th><th scope="col">结果</th></tr>
      </thead>
      <tbody>
        <template v-for="event in events" :key="event.event_id">
        <tr>
          <td>{{ event.created_at }}</td>
          <td>{{ event.action }}</td>
          <td>{{ event.actor_id }}</td>
          <td>{{ event.aggregate_id }}</td>
          <td>{{ event.result }}</td>
        </tr>
        <tr v-if="event.before_json || event.after_json" class="detail-row">
          <td colspan="5">
            <details>
              <summary>before / after</summary>
              <pre>{{ JSON.stringify({ before: event.before_json, after: event.after_json }, null, 2) }}</pre>
            </details>
          </td>
        </tr>
        </template>
      </tbody>
    </table>
    </div>
    <div class="pager">
      <button class="btn" :disabled="!history.length || loading" @click="prevPage">上一页</button>
      <button class="btn" :disabled="!nextCursor || loading" @click="nextPage">下一页</button>
    </div>
  </section>
</template>

<style scoped>
.view-tabs { display: flex; gap: 6px; margin-bottom: 8px; }
.view-tabs .btn.active { border-color: var(--accent); background: var(--accent-soft); color: var(--accent); }
.filters { display: flex; gap: 10px; align-items: end; flex-wrap: wrap; margin-bottom: 14px; }
.filters label { display: grid; gap: 4px; font-size: 13px; }
.filters input { padding: 6px 8px; border: 1px solid var(--line); border-radius: 6px; width: 150px; }
.audit-table { width: 100%; border-collapse: collapse; background: var(--panel); }
.audit-table th, .audit-table td { border-bottom: 1px solid var(--line); padding: 8px 10px; text-align: left; font-size: 13px; }
.audit-table th { background: #f3f4f6; }
.detail-row td { background: #fafafa; }
.stats { display: flex; gap: 10px; flex-wrap: wrap; margin-bottom: 10px; font-size: 13px; color: var(--muted); }
.stats span { background: var(--panel); border: 1px solid var(--line); border-radius: 10px; padding: 2px 8px; }
.pager { display: flex; gap: 8px; margin-top: 12px; }
.sr-only { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0, 0, 0, 0); white-space: nowrap; border: 0; }
pre { margin: 6px 0 0; font-size: 12px; white-space: pre-wrap; }
</style>
