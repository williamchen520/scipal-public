<script setup lang="ts">
import { onMounted, ref } from 'vue';
import { auditApi, type AuditEvent } from '../api/audit';

const events = ref<AuditEvent[]>([]);
const actor = ref('');
const action = ref('');
const since = ref('');
const until = ref('');
const limit = ref(50);
const cursor = ref('');
const history = ref<string[]>([]);
const nextCursor = ref('');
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
    const page = await auditApi.list({
      actor: actor.value,
      action: action.value,
      since: since.value,
      until: until.value,
      limit: Number(limit.value) || 50,
      cursor: cursor.value,
    });
    events.value = page.events;
    nextCursor.value = page.next_cursor || '';
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  } finally {
    loading.value = false;
  }
}

onMounted(load);
</script>

<template>
  <section>
    <h1>审计日志</h1>
    <form class="filters" @submit.prevent="search">
      <label>操作者<input v-model="actor" placeholder="user id" /></label>
      <label>动作<input v-model="action" placeholder="delete" /></label>
      <label>开始<input v-model="since" type="date" /></label>
      <label>结束<input v-model="until" type="date" /></label>
      <label>数量<input v-model.number="limit" type="number" min="1" max="200" /></label>
      <button class="btn" :disabled="loading">{{ loading ? '查询中…' : '查询' }}</button>
      <a class="btn" :href="auditApi.exportUrl({ actor, action, since, until })">导出 CSV</a>
    </form>
    <p v-if="error" class="error">{{ error }}</p>
    <p v-else-if="loading" class="muted">加载中…</p>
    <p v-else-if="events.length === 0" class="muted">没有匹配的审计事件。</p>
    <table v-else class="audit-table">
      <thead>
        <tr><th>时间</th><th>动作</th><th>操作者</th><th>对象</th><th>结果</th></tr>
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
    <div class="pager">
      <button class="btn" :disabled="!history.length || loading" @click="prevPage">上一页</button>
      <button class="btn" :disabled="!nextCursor || loading" @click="nextPage">下一页</button>
    </div>
  </section>
</template>

<style scoped>
.filters { display: flex; gap: 10px; align-items: end; flex-wrap: wrap; margin-bottom: 14px; }
.filters label { display: grid; gap: 4px; font-size: 13px; }
.filters input { padding: 6px 8px; border: 1px solid var(--line); border-radius: 6px; width: 150px; }
.audit-table { width: 100%; border-collapse: collapse; background: var(--panel); }
.audit-table th, .audit-table td { border-bottom: 1px solid var(--line); padding: 8px 10px; text-align: left; font-size: 13px; }
.audit-table th { background: #f3f4f6; }
.detail-row td { background: #fafafa; }
.pager { display: flex; gap: 8px; margin-top: 12px; }
pre { margin: 6px 0 0; font-size: 12px; white-space: pre-wrap; }
</style>
