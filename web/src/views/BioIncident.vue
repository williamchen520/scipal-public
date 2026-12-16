<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { useRoute } from 'vue-router';
import { bioApi, type BioIncident, type BioRepair } from '../api/bio';

const route = useRoute();
const incidentId = computed(() => String(route.params.incident_id || ''));
const incident = ref<BioIncident | null>(null);
const repairs = ref<BioRepair[]>([]);
const loading = ref(true);
const error = ref('');

async function load() {
  loading.value = true;
  error.value = '';
  try {
    const [row, repairPage] = await Promise.all([
      bioApi.getIncident(incidentId.value),
      bioApi.listIncidentRepairs(incidentId.value),
    ]);
    incident.value = row;
    repairs.value = repairPage.repairs || [];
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
    <p v-if="loading" class="muted" aria-live="polite">加载 Incident…</p>
    <p v-else-if="error" class="error" role="alert">{{ error }}</p>
    <template v-else-if="incident">
      <RouterLink class="back" to="/bio/platform">← Platform Audit</RouterLink>
      <div class="incident-head">
        <div>
          <h1>{{ incident.incident_id }} <span class="badge">{{ incident.status }}</span></h1>
          <p class="muted">run {{ incident.run_id || '—' }} · {{ incident.error_code || '—' }} · {{ incident.error_class || '—' }}</p>
        </div>
      </div>

      <section class="bio-card">
        <h2>Incident</h2>
        <dl>
          <dt>Message</dt><dd>{{ incident.message || '—' }}</dd>
          <dt>Simulation</dt><dd>{{ incident.simulation ? 'true（流程仿真，不是真实生产）' : 'false' }}</dd>
          <dt>Retryable</dt><dd>{{ incident.retryable ? 'true' : 'false' }}</dd>
          <dt>Attempt</dt><dd>{{ incident.attempt || '—' }}</dd>
          <dt>Created</dt><dd>{{ incident.created_at || '—' }}</dd>
        </dl>
        <p class="muted">此页面只读。审批 repair / close / resume 仍必须由 human action 完成，不在本页自动执行。</p>
      </section>

      <section class="bio-card">
        <h2>Repairs</h2>
        <p v-if="!repairs.length" class="muted">没有 repair record。</p>
        <div v-else class="table-wrap">
        <table class="bio-table">
          <thead><tr><th>Repair</th><th>Type</th><th>Status</th><th>Diagnosis</th><th>Created</th></tr></thead>
          <tbody>
            <tr v-for="repair in repairs" :key="repair.repair_id">
              <td><code>{{ repair.repair_id }}</code></td>
              <td>{{ repair.repair_type || '—' }}</td>
              <td><span class="badge">{{ repair.status }}</span></td>
              <td>{{ repair.diagnosis || '—' }}</td>
              <td>{{ repair.created_at || '—' }}</td>
            </tr>
          </tbody>
        </table>
        </div>
      </section>
    </template>
  </section>
</template>

<style scoped>
.incident-head { display: flex; justify-content: space-between; margin-bottom: 12px; }
.bio-card { background: #fff; border: 1px solid var(--line); border-radius: 8px; padding: 14px; margin-bottom: 12px; }
.bio-card h2 { margin: 0 0 10px; font-size: 16px; }
.bio-table { width: 100%; border-collapse: collapse; font-size: 12px; }
.bio-table th, .bio-table td { text-align: left; padding: 6px 8px; border-bottom: 1px solid var(--line); vertical-align: top; }
dl { display: grid; grid-template-columns: 100px minmax(0, 1fr); gap: 6px 10px; margin: 0; font-size: 13px; }
dt { color: var(--muted); }
dd { margin: 0; overflow-wrap: anywhere; }
.bio-card { min-width: 0; }
</style>
