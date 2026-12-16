<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { arbitrationApi, type ArbitrationDetail, type ArbitrationTicket } from '../api/arbitration';

const route = useRoute();
const router = useRouter();
const tickets = ref<ArbitrationTicket[]>([]);
const detail = ref<ArbitrationDetail | null>(null);
const claimId = ref(typeof route.query.claim === 'string' ? route.query.claim : '');
const reason = ref('');
const loading = ref(true);
const busy = ref(false);
const error = ref('');

const actions = computed(() => {
  const state = detail.value?.ticket?.state || '';
  if (state === 'none' || state === 'pending') return [{ action: 'reviewing', label: '开始审查' }];
  if (state === 'reviewing') {
    return [
      { action: 'accept_main', label: '采纳主立场' },
      { action: 'accept_side', label: '采纳对立立场' },
      { action: 'reject_rerun', label: '驳回并重跑' },
      { action: 'disputed', label: '标记争议' },
    ];
  }
  if (state === 'disputed') {
    return [
      { action: 'reviewing', label: '重新审查' },
      { action: 'reject_rerun', label: '驳回并重跑' },
    ];
  }
  if (state === 'accepted_main' || state === 'accepted_side') {
    return [{ action: 'disputed', label: '重新标记争议' }];
  }
  if (state === 'rejected_rerun') return [{ action: 'reviewing', label: '开始再审' }];
  return [];
});

async function loadList() {
  loading.value = true;
  error.value = '';
  try {
    tickets.value = (await arbitrationApi.list()).tickets || [];
    if (!claimId.value && tickets.value.length) claimId.value = tickets.value[0].claim_id || '';
    if (claimId.value) await loadDetail();
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  } finally {
    loading.value = false;
  }
}

async function loadDetail() {
  if (!claimId.value) return;
  detail.value = await arbitrationApi.get(claimId.value);
  await router.replace({ path: '/hitl', query: { claim: claimId.value } });
}

async function select(claim: string) {
  claimId.value = claim;
  reason.value = '';
  error.value = '';
  try {
    await loadDetail();
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  }
}

async function apply(action: string) {
  if (!claimId.value || busy.value) return;
  busy.value = true;
  error.value = '';
  try {
    await arbitrationApi.act(claimId.value, action, reason.value.trim());
    reason.value = '';
    await loadList();
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  } finally {
    busy.value = false;
  }
}

onMounted(loadList);
</script>

<template>
  <section>
    <h1>HITL / 仲裁</h1>
    <p v-if="loading" class="muted" aria-live="polite">加载中…</p>
    <p v-else-if="error" class="error" role="alert">{{ error }}</p>
    <div class="layout">
      <aside class="ticket-list">
        <button
          v-for="ticket in tickets"
          :key="ticket.claim_id"
          class="ticket"
          :class="{ active: ticket.claim_id === claimId, overdue: ticket.overdue }"
          @click="select(ticket.claim_id || '')"
        >
          <strong>{{ ticket.claim_id }}</strong>
          <span class="badge">{{ ticket.state || 'none' }}</span>
          <span v-if="ticket.overdue" class="badge badge-danger">超时</span>
        </button>
        <p v-if="!tickets.length" class="muted">没有待处理工单。</p>
      </aside>
      <article v-if="detail" class="detail">
        <h2>{{ detail.claim_id }}</h2>
        <p class="claim">{{ detail.claim_text || '（无 claim 文本）' }}</p>
        <p class="muted">
          状态：{{ detail.status || '—' }} · 工单：{{ detail.ticket?.state || 'none' }}
          <span v-if="detail.ticket?.overdue" class="error"> · 已超时</span>
        </p>
        <div class="counts">
          <span>支持 {{ detail.evidence?.supports || 0 }}</span>
          <span>反对 {{ detail.evidence?.opposes || 0 }}</span>
          <span>中立 {{ detail.evidence?.neutral || 0 }}</span>
        </div>
        <ul class="evidence">
          <li v-for="(item, index) in detail.evidence?.items || []" :key="index">
            <span class="badge">{{ item.relation || 'neutral' }}</span>
            <strong>{{ item.paper_id || '—' }}</strong>
            <p v-if="item.quote">{{ item.quote }}</p>
          </li>
        </ul>
        <label class="reason">理由
          <textarea v-model="reason" rows="3" placeholder="记录人工判断依据" :disabled="busy" />
        </label>
        <div class="actions">
          <button v-for="item in actions" :key="item.action" class="btn" :disabled="busy" @click="apply(item.action)">
            {{ item.label }}
          </button>
        </div>
      </article>
    </div>
  </section>
</template>

<style scoped>
.layout { display: grid; grid-template-columns: 280px 1fr; gap: 16px; align-items: start; }
.ticket-list { display: grid; gap: 6px; }
.ticket { text-align: left; border: 1px solid var(--line); background: var(--panel); border-radius: 6px; padding: 8px 10px; cursor: pointer; display: flex; gap: 6px; align-items: center; flex-wrap: wrap; }
.ticket.active { border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent); }
.ticket.overdue { background: #fff7ed; }
.detail { background: var(--panel); border: 1px solid var(--line); border-radius: 8px; padding: 14px 16px; }
.detail h2 { margin: 0 0 8px; font-size: 18px; }
.claim { white-space: pre-wrap; line-height: 1.5; }
.counts { display: flex; gap: 10px; font-size: 13px; color: var(--muted); margin: 8px 0; }
.evidence { list-style: none; padding: 0; margin: 0; display: grid; gap: 8px; }
.evidence li { border-top: 1px solid var(--line); padding-top: 8px; font-size: 13px; }
.evidence p { margin: 4px 0; color: var(--muted); }
.reason { display: grid; gap: 4px; font-size: 13px; margin-top: 12px; }
.reason textarea { padding: 8px; border: 1px solid var(--line); border-radius: 6px; font: inherit; resize: vertical; width: 100%; }
.actions { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 10px; }
@media (max-width: 760px) { .layout { grid-template-columns: 1fr; } }
</style>
