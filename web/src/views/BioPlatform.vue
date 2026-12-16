<script setup lang="ts">
import { onMounted, ref } from 'vue';
import { bioApi, type BioAuditReport, type BioIncident, type BioReadiness } from '../api/bio';

const readiness = ref<BioReadiness | null>(null);
const report = ref<BioAuditReport | null>(null);
const incidents = ref<BioIncident[]>([]);
const loading = ref(true);
const error = ref('');

function detail(value: unknown): string {
  if (value === null || value === undefined) return '—';
  if (typeof value === 'string' || typeof value === 'number' || typeof value === 'boolean') return String(value);
  return JSON.stringify(value);
}

async function load() {
  loading.value = true;
  error.value = '';
  try {
    const [r, a, i] = await Promise.all([
      bioApi.getPlatformReadiness(),
      bioApi.getPlatformAuditReport(20),
      bioApi.listIncidents(),
    ]);
    readiness.value = r;
    report.value = a;
    incidents.value = i.incidents || [];
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  } finally {
    loading.value = false;
  }
}

onMounted(load);
</script>

<template>
  <section class="bio-page">
    <div class="bio-head">
      <div>
        <h1>Platform Audit</h1>
        <p class="muted">Readiness / audit report / incident queue · 只读运营视图</p>
      </div>
      <button class="btn" :disabled="loading" @click="load">刷新</button>
    </div>

    <p v-if="loading" class="muted" aria-live="polite">加载平台审计状态…</p>
    <p v-if="error" class="error" role="alert">{{ error }}</p>

    <template v-if="!loading && !error && readiness && report">
      <section class="bio-card" :class="readiness.status === 'ready' ? 'ready' : 'not-ready'">
        <div class="status-row">
          <div>
            <h2>Readiness</h2>
            <span class="big-status">{{ readiness.status }}</span>
          </div>
          <div class="status-meta">
            <span class="muted">generated_at {{ readiness.generated_at }}</span>
            <span class="muted">workspace {{ readiness.workspace_id }}</span>
          </div>
        </div>
        <p v-if="(readiness.blockers || []).length" class="blockers">
          Blockers: <code>{{ (readiness.blockers || []).join(', ') }}</code>
        </p>
        <p v-else class="muted">没有本地 blocker。</p>
        <div class="table-wrap">
        <table class="bio-table">
          <thead><tr><th>Check</th><th>Status</th><th>Detail</th></tr></thead>
          <tbody>
            <tr v-for="check in (readiness.checks || [])" :key="check.id">
              <td>{{ check.id }}</td>
              <td><span class="badge" :class="check.ok ? 'ok' : 'bad'">{{ check.ok ? 'ok' : 'blocked' }}</span></td>
              <td><code>{{ detail(check.detail) }}</code></td>
            </tr>
          </tbody>
        </table>
        </div>
        <h3>Counts</h3>
        <div class="counts">
          <span v-for="(value, key) in (readiness.counts || {})" :key="key"><strong>{{ value }}</strong> {{ key }}</span>
        </div>
      </section>

      <section class="bio-card">
        <h2>External / deferred</h2>
        <div class="deferred">
          <span v-for="item in (readiness.external_requirements || [])" :key="String(item.id)" class="badge">
            {{ item.id }} · {{ item.status }}
          </span>
        </div>
        <p class="muted">这些是外部环境验收项，不计入本地 readiness blockers，也不代表已通过。</p>
      </section>

      <section class="bio-card">
        <h2>Incidents</h2>
        <p v-if="!incidents.length" class="muted">没有 incident。</p>
        <div v-else class="table-wrap">
        <table class="bio-table">
          <thead><tr><th>Incident</th><th>Run</th><th>Status</th><th>Error</th><th>Simulation</th></tr></thead>
          <tbody>
            <tr v-for="incident in incidents" :key="incident.incident_id">
              <td><RouterLink :to="`/bio/incidents/${encodeURIComponent(incident.incident_id)}`">{{ incident.incident_id }}</RouterLink></td>
              <td>{{ incident.run_id || '—' }}</td>
              <td><span class="badge" :class="incident.status === 'closed' ? 'ok' : 'warn'">{{ incident.status }}</span></td>
              <td>{{ incident.error_code || '—' }}</td>
              <td>{{ incident.simulation ? 'yes' : 'no' }}</td>
            </tr>
          </tbody>
        </table>
        </div>
      </section>

      <section class="bio-card">
        <h2>Audit report</h2>
        <div class="counts">
          <span v-for="(value, key) in (report.counts || {})" :key="key"><strong>{{ value }}</strong> {{ key }}</span>
        </div>
        <h3>Recent runs</h3>
        <div v-if="(report.recent?.runs || []).length" class="table-wrap">
        <table class="bio-table">
          <thead><tr><th>Run</th><th>Status</th><th>Tool</th><th>Tier</th></tr></thead>
          <tbody>
            <tr v-for="run in (report.recent?.runs || [])" :key="String(run.run_id)">
              <td><RouterLink :to="`/bio/runs/${encodeURIComponent(String(run.run_id))}`">{{ run.run_id }}</RouterLink></td>
              <td>{{ run.status }}</td>
              <td>{{ run.tool_id }}@{{ run.tool_version }}</td>
              <td>{{ run.validation_tier || '—' }}</td>
            </tr>
          </tbody>
        </table>
        </div>
        <p v-else class="muted">没有 run。</p>
        <p class="muted">audit-report 只读汇总；不自动批准、关闭或修改任何对象。</p>
      </section>
    </template>
  </section>
</template>

<style scoped>
.bio-head { display: flex; justify-content: space-between; gap: 16px; align-items: flex-start; margin-bottom: 12px; }
.bio-card { background: #fff; border: 1px solid var(--line); border-radius: 8px; padding: 14px; margin-bottom: 12px; }
.bio-card h2 { margin: 0 0 10px; font-size: 16px; }
.ready { border-color: #86efac; }
.not-ready { border-color: #fcd34d; }
.status-row { display: flex; justify-content: space-between; gap: 16px; align-items: flex-start; }
.big-status { font-size: 24px; font-weight: 700; }
.status-meta { display: flex; flex-direction: column; gap: 3px; text-align: right; }
.blockers { background: #fffbeb; border: 1px solid #fde68a; padding: 8px 10px; border-radius: 6px; }
.counts { display: flex; flex-wrap: wrap; gap: 10px 18px; margin: 8px 0; }
.counts strong { font-size: 17px; }
.deferred { display: flex; flex-wrap: wrap; gap: 6px; }
.bio-table { width: 100%; border-collapse: collapse; font-size: 12px; }
.bio-table th, .bio-table td { text-align: left; padding: 6px 8px; border-bottom: 1px solid var(--line); vertical-align: top; }
.badge.ok { background: #ecfdf5; color: #047857; }
.badge.bad { background: #fef2f2; color: var(--danger); }
.badge.warn { background: #fffbeb; color: #b45309; }
</style>
