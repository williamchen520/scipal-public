<script setup lang="ts">
import { onMounted, ref } from 'vue';
import { auditApi, type AuditEvent } from '../api/audit';

const events = ref<AuditEvent[]>([]);
const actor = ref('');
const action = ref('');
const limit = ref(50);
const loading = ref(false);
const error = ref('');

async function load() {
  loading.value = true;
  error.value = '';
  try {
    events.value = (await auditApi.list({
      actor: actor.value,
      action: action.value,
      limit: Number(limit.value) || 50,
    })).events;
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
    <form class="filters" @submit.prevent="load">
      <label>操作者<input v-model="actor" placeholder="user id" /></label>
      <label>动作<input v-model="action" placeholder="delete" /></label>
      <label>数量<input v-model.number="limit" type="number" min="1" max="200" /></label>
      <button class="btn" :disabled="loading">{{ loading ? '查询中…' : '查询' }}</button>
    </form>
    <p v-if="error" class="error">{{ error }}</p>
    <p v-else-if="loading" class="muted">加载中…</p>
    <p v-else-if="events.length === 0" class="muted">没有匹配的审计事件。</p>
    <table v-else class="audit-table">
      <thead>
        <tr><th>时间</th><th>动作</th><th>操作者</th><th>对象</th><th>结果</th></tr>
      </thead>
      <tbody>
        <tr v-for="event in events" :key="event.event_id">
          <td>{{ event.created_at }}</td>
          <td>{{ event.action }}</td>
          <td>{{ event.actor_id }}</td>
          <td>{{ event.aggregate_id }}</td>
          <td>{{ event.result }}</td>
        </tr>
      </tbody>
    </table>
  </section>
</template>

<style scoped>
.filters { display: flex; gap: 10px; align-items: end; flex-wrap: wrap; margin-bottom: 14px; }
.filters label { display: grid; gap: 4px; font-size: 13px; }
.filters input { padding: 6px 8px; border: 1px solid var(--line); border-radius: 6px; width: 150px; }
.audit-table { width: 100%; border-collapse: collapse; background: var(--panel); }
.audit-table th, .audit-table td { border-bottom: 1px solid var(--line); padding: 8px 10px; text-align: left; font-size: 13px; }
.audit-table th { background: #f3f4f6; }
</style>
