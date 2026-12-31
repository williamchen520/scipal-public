<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { useRoute } from 'vue-router';
import {
  bioApi,
  type BioArtifact,
  type BioDecisionTrace,
  type BioObservation,
  type BioReview,
  type BioRun,
} from '../api/bio';

const route = useRoute();
const runId = computed(() => String(route.params.run_id || ''));
const run = ref<BioRun | null>(null);
const observations = ref<BioObservation[]>([]);
const artifacts = ref<BioArtifact[]>([]);
const reviews = ref<BioReview[]>([]);
const traces = ref<BioDecisionTrace[]>([]);
const loading = ref(true);
const busy = ref(false);
const error = ref('');
const notice = ref('');
const claimId = ref('');
const selectedMetric = ref('');
const threshold = ref('');
const qcReason = ref('');

const metrics = computed<Record<string, unknown>>(() => {
  const value = run.value?.metrics_json;
  if (value && typeof value === 'object') return value as Record<string, unknown>;
  if (typeof value === 'string' && value.trim()) {
    try { return JSON.parse(value) as Record<string, unknown>; } catch { return {}; }
  }
  return {};
});
const metricNames = computed(() => Object.keys(metrics.value));

async function load() {
  loading.value = true;
  error.value = '';
  try {
    const [runRow, obsPage, artifactPage, reviewPage] = await Promise.all([
      bioApi.getRun(runId.value),
      bioApi.listObservations(runId.value),
      bioApi.listRunArtifacts(runId.value),
      bioApi.listRunReviews(runId.value),
    ]);
    run.value = runRow;
    observations.value = obsPage.observations || [];
    artifacts.value = (artifactPage.artifacts || runRow.artifact_refs || []) as BioArtifact[];
    reviews.value = reviewPage.reviews || [];
    if (runRow.case_id) {
      try {
        const tracePage = await bioApi.listDecisionTraces(runRow.case_id);
        traces.value = tracePage.decision_traces || [];
      } catch {
        traces.value = [];
      }
    } else {
      traces.value = [];
    }
    if (!metricNames.value.includes(selectedMetric.value)) selectedMetric.value = metricNames.value[0] || '';
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  } finally {
    loading.value = false;
  }
}

async function submitQc(verdict: string) {
  if (!run.value || busy.value) return;
  busy.value = true;
  notice.value = '';
  error.value = '';
  try {
    await bioApi.createRunReview(runId.value, { verdict, next_action: qcReason.value.trim() });
    qcReason.value = '';
    notice.value = 'QC review 已记录';
    await load();
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  } finally {
    busy.value = false;
  }
}

async function attachEvidence() {
  if (!run.value || busy.value || !claimId.value.trim() || !selectedMetric.value) return;
  busy.value = true;
  notice.value = '';
  error.value = '';
  try {
    const payload: Record<string, unknown> = {
      claim_id: claimId.value.trim(),
      metric: selectedMetric.value,
      relation: 'supports',
      rationale: 'attach from run QC page',
    };
    if (threshold.value.trim()) payload.threshold = Number(threshold.value);
    await bioApi.attachComputedEvidence(runId.value, payload);
    notice.value = 'computed evidence 已挂到 claim';
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  } finally {
    busy.value = false;
  }
}

onMounted(load);
</script>

<template>
  <section class="bio-page">
    <p v-if="loading" class="muted" aria-live="polite">加载 Run…</p>
    <p v-else-if="error" class="error" role="alert">{{ error }}</p>
    <template v-else-if="run">
      <div class="run-head">
        <div>
          <RouterLink v-if="run.case_id" class="back" :to="`/bio/cases/${encodeURIComponent(run.case_id)}`">← Case Cockpit</RouterLink>
          <RouterLink v-else class="back" to="/bio/cases">← Bio Cases</RouterLink>
          <h1>{{ run.run_id }} <span class="badge">{{ run.status }}</span></h1>
          <p class="muted">{{ run.tool_id }}<span v-if="run.tool_version">@{{ run.tool_version }}</span> · site {{ run.site_id || '—' }} · run v{{ run.run_version || 1 }}</p>
        </div>
        <div class="run-meta">
          <div class="muted">plan_hash</div>
          <code>{{ run.plan_hash || '—' }}</code>
        </div>
      </div>

      <p v-if="notice" class="notice">{{ notice }}</p>
      <div
        v-if="run.status === 'failed' || run.error_code || run.error_message"
        class="failure-panel"
        role="alert"
      >
        <strong>执行失败/异常</strong>
        <div>
          <code>{{ run.error_code || 'unknown_error' }}</code>
          <span>{{ run.error_message || '没有错误详情' }}</span>
        </div>
        <RouterLink
          v-if="run.case_id"
          :to="`/bio/cases/${encodeURIComponent(run.case_id)}`"
        >
          查看 Case Cockpit 与来源 / 决策记录
        </RouterLink>
      </div>

      <div class="run-grid">
        <section class="bio-card">
          <h2>Execution</h2>
          <dl>
            <dt>Status</dt><dd>{{ run.status }}</dd>
            <dt>Case</dt><dd>{{ run.case_id || '—' }}</dd>
            <dt>TaskGraph</dt><dd>{{ run.task_graph_id || '—' }}</dd>
            <dt>Release</dt><dd>{{ run.tool_release_id || '—' }}</dd>
            <dt>Error</dt><dd>{{ run.error_code || '—' }} {{ run.error_message || '' }}</dd>
          </dl>
          <h3>Observations</h3>
          <ul v-if="observations.length" class="event-list">
            <li v-for="obs in observations" :key="obs.observation_id">
              <strong>#{{ obs.sequence }} {{ obs.state }}</strong>
              <span class="muted"> · {{ obs.observed_at || '' }}</span>
              <div class="muted">counts: {{ JSON.stringify(obs.counts || {}) }}</div>
            </li>
          </ul>
          <p v-else class="muted">暂无 execution observation。</p>
        </section>

        <section class="bio-card">
          <h2>QC Metrics</h2>
          <p v-if="!metricNames.length" class="muted">run 尚未产生 metrics。</p>
          <div v-else class="table-wrap">
          <table class="bio-table">
            <thead><tr><th>Metric</th><th>Value</th></tr></thead>
            <tbody>
              <tr v-for="name in metricNames" :key="name"><td>{{ name }}</td><td>{{ String(metrics[name]) }}</td></tr>
            </tbody>
          </table>
          </div>

          <h3>QC Review</h3>
          <textarea v-model="qcReason" rows="2" placeholder="review note / next action"></textarea>
          <div class="action-row">
            <button class="btn" :disabled="busy" @click="submitQc('supported')">通过</button>
            <button class="btn" :disabled="busy" @click="submitQc('needs_work')">需复核</button>
            <button class="btn btn-danger" :disabled="busy" @click="submitQc('refuted')">拒绝</button>
          </div>
          <ul v-if="reviews.length" class="event-list">
            <li v-for="review in reviews" :key="review.review_id">
              <span class="badge">{{ review.verdict }}</span>
              <span>{{ review.next_action || '' }}</span>
            </li>
          </ul>
        </section>

        <section class="bio-card">
          <h2>来源 / 决策记录</h2>
          <p v-if="!traces.length" class="muted">暂无来源 / 决策记录。</p>
          <ul v-else class="event-list">
            <li v-for="trace in traces" :key="trace.trace_id">
              <strong>{{ trace.decision_type || 'decision' }}</strong>
              <span class="muted"> · {{ trace.actor || '—' }} · {{ trace.created_at || '' }}</span>
              <div>{{ trace.rationale || '' }}</div>
            </li>
          </ul>
        </section>

        <section class="bio-card">
          <h2>Artifacts</h2>
          <p v-if="!artifacts.length" class="muted">暂无 artifacts。</p>
          <div v-else class="table-wrap">
          <table class="bio-table">
            <thead><tr><th>Artifact</th><th>Role</th><th>SHA256</th></tr></thead>
            <tbody>
              <tr v-for="artifact in artifacts" :key="artifact.artifact_id || artifact.sha256">
                <td><code>{{ artifact.artifact_id || '—' }}</code></td>
                <td>{{ artifact.role || '—' }}</td>
                <td><code>{{ artifact.sha256 || '—' }}</code></td>
              </tr>
            </tbody>
          </table>
          </div>
        </section>

        <section class="bio-card">
          <h2>Computed Evidence</h2>
          <p class="muted">需要已有 claim；不会自动创建或接受 claim。</p>
          <label>Claim ID<input v-model="claimId" placeholder="claim_..." /></label>
          <label>Metric
            <select v-model="selectedMetric">
              <option v-for="name in metricNames" :key="name" :value="name">{{ name }}</option>
            </select>
          </label>
          <label>Threshold（可选）<input v-model="threshold" inputmode="decimal" placeholder="0.70" /></label>
          <button class="btn btn-primary" :disabled="busy || !claimId.trim() || !selectedMetric" @click="attachEvidence">挂到 claim</button>
        </section>
      </div>
    </template>
  </section>
</template>

<style scoped>
.run-head { display: flex; justify-content: space-between; gap: 16px; align-items: flex-start; }
.run-head h1 { margin: 6px 0; }
.run-meta { max-width: 420px; text-align: right; }
.run-meta code { display: block; overflow-wrap: anywhere; font-size: 11px; }
.back { font-size: 12px; }
.notice { padding: 8px 10px; background: #ecfdf5; border: 1px solid #a7f3d0; border-radius: 6px; color: #065f46; }
.failure-panel { padding: 10px 12px; margin: 10px 0; background: #fef2f2; border: 1px solid #fecaca; border-radius: 8px; color: #991b1b; display: grid; gap: 6px; font-size: 13px; }
.run-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
.bio-card { background: #fff; border: 1px solid var(--line); border-radius: 8px; padding: 14px; min-width: 0; }
.bio-card h2 { margin: 0 0 10px; font-size: 15px; }
dl { display: grid; grid-template-columns: 80px 1fr; gap: 4px 8px; font-size: 13px; }
dt { color: var(--muted); }
dd { margin: 0; overflow-wrap: anywhere; }
h3 { margin: 16px 0 6px; font-size: 13px; }
.bio-table { width: 100%; border-collapse: collapse; font-size: 12px; }
.bio-table th, .bio-table td { text-align: left; padding: 5px 4px; border-bottom: 1px solid var(--line); overflow-wrap: anywhere; }
.event-list { list-style: none; padding: 0; margin: 8px 0 0; display: grid; gap: 6px; font-size: 12px; }
label { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: var(--muted); margin-bottom: 8px; }
input, select, textarea { border: 1px solid var(--line); border-radius: 6px; padding: 6px; font: inherit; }
textarea { width: 100%; }
.action-row { display: flex; gap: 6px; margin: 8px 0; }
.btn-primary { background: var(--accent); color: #fff; border-color: var(--accent); }
@media (max-width: 800px) { .run-grid { grid-template-columns: 1fr; } }
</style>
