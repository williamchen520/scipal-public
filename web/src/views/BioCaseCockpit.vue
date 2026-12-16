<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { useRoute } from 'vue-router';
import { bioApi, type BioCase, type BioDecisionTrace, type BioModePolicy, type BioReport, type BioReview, type BioRun, type BioTaskGraph } from '../api/bio';

const route = useRoute();
const caseId = computed(() => String(route.params.case_id || ''));
const bioCase = ref<BioCase | null>(null);
const graphs = ref<BioTaskGraph[]>([]);
const runs = ref<BioRun[]>([]);
const reports = ref<BioReport[]>([]);
const reviews = ref<BioReview[]>([]);
const traces = ref<BioDecisionTrace[]>([]);
const modePolicy = ref<BioModePolicy | null>(null);
const modeBusy = ref(false);
const modeNotice = ref('');
const loading = ref(true);
const error = ref('');

const latestGraph = computed(() => graphs.value[0] || null);
const latestReport = computed(() => reports.value[0] || null);
const derivedState = computed(() => {
  if (!latestGraph.value) return 'planning';
  if (latestGraph.value.status === 'awaiting_review') return 'awaiting_plan_approval';
  if (latestGraph.value.status !== 'approved') return 'blocked';
  if (!runs.value.length) return 'ready_to_run';
  if (runs.value.some((run) => ['queued', 'running'].includes(run.status))) return 'running';
  if (runs.value.some((run) => run.status === 'failed')) return 'failed';
  if (!latestReport.value) return 'awaiting_qc_review';
  if (latestReport.value.status === 'draft') return 'report_draft';
  if (latestReport.value.status === 'reviewed') return 'awaiting_report_signoff';
  if (latestReport.value.status === 'signed') return 'signed';
  return 'report_draft';
});
const nextAction = computed(() => {
  if (derivedState.value === 'planning') return '先创建 TaskGraph（W2 Plan 页面）';
  if (derivedState.value === 'awaiting_plan_approval') return '等待人类批准 TaskGraph';
  if (derivedState.value === 'ready_to_run') return '计划已批准，进入 run（W3）';
  if (derivedState.value === 'running') return 'run 执行中，查看 observation';
  if (derivedState.value === 'failed') return 'run 失败，查看错误并重试';
  if (derivedState.value === 'awaiting_qc_review') return '检查 QC 与 computed evidence';
  if (derivedState.value === 'report_draft') return '完善报告（W4）';
  if (derivedState.value === 'awaiting_report_signoff') return '等待人工签字';
  if (derivedState.value === 'signed') return '报告已签字';
  return '现在没有待处理动作';
});
const contextText = computed(() => JSON.stringify(bioCase.value?.context || {}, null, 2));

async function load() {
  loading.value = true;
  error.value = '';
  try {
    const id = caseId.value;
    const [caseRow, mode, taskGraphPage, runPage, reportPage, reviewPage, tracePage] = await Promise.all([
      bioApi.getCase(id), bioApi.getCaseMode(id), bioApi.listTaskGraphs(id), bioApi.listRuns(id), bioApi.listReports(id),
      bioApi.listReviews(id), bioApi.listDecisionTraces(id),
    ]);
    bioCase.value = caseRow;
    modePolicy.value = mode;
    graphs.value = taskGraphPage.task_graphs || [];
    runs.value = runPage.runs || [];
    reports.value = reportPage.reports || [];
    reviews.value = reviewPage.reviews || [];
    traces.value = tracePage.decision_traces || [];
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  } finally {
    loading.value = false;
  }
}

async function switchMode(mode: string) {
  if (modeBusy.value || mode === modePolicy.value?.mode) return;
  modeBusy.value = true;
  error.value = '';
  modeNotice.value = '';
  try {
    await bioApi.setCaseMode(caseId.value, mode, 'switch from Case Cockpit');
    modeNotice.value = `已切换为 ${mode}`;
    await load();
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  } finally {
    modeBusy.value = false;
  }
}

function short(value: string | null | undefined, n = 18) {
  const text = value == null || value === '' ? '—' : String(value);
  return text.length > n ? `${text.slice(0, n)}…` : text;
}
onMounted(load);
</script>

<template>
  <section class="bio-page">
    <p v-if="loading" class="muted" aria-live="polite">加载 Case Cockpit…</p>
    <p v-else-if="error" class="error" role="alert">{{ error }}</p>
    <template v-else-if="bioCase">
      <div class="cockpit-head">
        <div>
          <RouterLink class="back" to="/bio/cases">← Bio Cases</RouterLink>
          <h1>{{ bioCase.title || bioCase.case_id }}</h1>
          <p class="muted">{{ bioCase.assay || '未指定 assay' }} · {{ bioCase.organism || '未指定 organism' }} · {{ bioCase.data_class }}</p>
        </div>
        <div class="state-box">
          <span class="badge">{{ bioCase.status || 'draft' }}</span>
          <strong>{{ derivedState }}</strong>
        </div>
      </div>

      <p class="next-action">
        <strong>下一步：</strong>{{ nextAction }}
        <RouterLink class="plan-link" :to="`/bio/cases/${encodeURIComponent(caseId)}/plan`">打开 Plan</RouterLink>
      </p>

      <div class="mode-panel">
        <div>
          <strong>Mode: {{ modePolicy?.label || bioCase.mode || 'Research' }}</strong>
          <span class="muted"> · {{ modePolicy?.description || 'Research Mode' }}</span>
          <div class="muted">Gates: {{ (modePolicy?.gates || []).join(' · ') }} · agent approval: {{ modePolicy?.agent_may_approve ? 'allowed' : 'blocked' }}</div>
        </div>
        <div class="mode-actions">
          <button class="btn" :disabled="modeBusy || modePolicy?.mode === 'research'" @click="switchMode('research')">Research</button>
          <button class="btn" :disabled="modeBusy || modePolicy?.mode === 'regulated'" @click="switchMode('regulated')">Regulated</button>
        </div>
      </div>
      <p v-if="modeNotice" class="notice">{{ modeNotice }}</p>

      <div class="cockpit-grid">
        <section class="bio-card">
          <h2>Context / Data</h2>
          <dl>
            <dt>Case</dt><dd>{{ bioCase.case_id }}</dd>
            <dt>Objective</dt><dd>{{ bioCase.objective || '—' }}</dd>
            <dt>Created</dt><dd>{{ bioCase.created_at || '—' }}</dd>
          </dl>
          <pre class="context">{{ contextText }}</pre>
        </section>

        <section class="bio-card">
          <h2>TaskGraph</h2>
          <p v-if="!latestGraph" class="muted">还没有 TaskGraph；W2 页面将用于创建和批准计划。</p>
          <template v-else>
            <dl>
              <dt>Graph</dt><dd>{{ latestGraph.task_graph_id }} · v{{ latestGraph.version }}</dd>
              <dt>Status</dt><dd><span class="badge">{{ latestGraph.status }}</span></dd>
              <dt>Plan hash</dt><dd class="mono">{{ short(latestGraph.plan_hash, 26) }}</dd>
            </dl>
            <ul class="node-list">
              <li v-for="node in latestGraph.graph?.nodes || []" :key="node.node_id">
                <code>{{ node.node_id }}</code>
                <span class="muted">{{ node.kind || 'node' }}<span v-if="node.gate"> · gate: {{ node.gate }}</span></span>
              </li>
            </ul>
          </template>
        </section>

        <section class="bio-card">
          <h2>Runs</h2>
          <p v-if="!runs.length" class="muted">暂无 run。计划批准后才能启动。</p>
          <div v-else class="table-wrap">
          <table class="bio-table">
            <thead><tr><th>Run</th><th>状态</th><th>Site</th><th>Tool</th></tr></thead>
            <tbody>
              <tr v-for="run in runs" :key="run.run_id">
                <td><RouterLink :to="`/bio/runs/${encodeURIComponent(run.run_id)}`"><code>{{ short(run.run_id) }}</code></RouterLink></td>
                <td><span class="badge">{{ run.status }}</span></td>
                <td>{{ run.site_id || '—' }}</td>
                <td>{{ run.tool_id || '—' }}<span v-if="run.tool_version">@{{ run.tool_version }}</span></td>
              </tr>
            </tbody>
          </table>
          </div>
        </section>

        <section class="bio-card">
          <h2>Report <RouterLink class="plan-link" :to="`/bio/cases/${encodeURIComponent(caseId)}/report`">打开 Report</RouterLink></h2>
          <p v-if="!latestReport" class="muted">还没有报告。</p>
          <template v-else>
            <dl>
              <dt>Report</dt><dd>{{ latestReport.report_id }} · r{{ latestReport.revision }}</dd>
              <dt>Status</dt><dd><span class="badge">{{ latestReport.status }}</span></dd>
              <dt>Signoff</dt><dd>{{ latestReport.human_signoff || '未签字' }}</dd>
            </dl>
          </template>
        </section>

        <section class="bio-card">
          <h2>Reviews</h2>
          <p v-if="!reviews.length" class="muted">暂无 review。</p>
          <ul v-else class="event-list timeline">
            <li v-for="review in reviews" :key="review.review_id">
              <span class="badge">{{ review.verdict }}</span>
              <span>{{ review.subject_type }} / {{ short(review.subject_id) }}</span>
              <div class="muted">{{ review.next_action || review.risks?.join('; ') || '' }}</div>
            </li>
          </ul>
        </section>

        <section class="bio-card">
          <h2>Audit / Decision Trace</h2>
          <p v-if="!traces.length" class="muted">暂无 decision trace。</p>
          <ul v-else class="event-list timeline">
            <li v-for="trace in traces" :key="trace.trace_id">
              <strong>{{ trace.decision_type || 'decision' }}</strong>
              <span class="muted"> · {{ trace.actor || '—' }} · {{ trace.created_at || '' }}</span>
              <div>{{ trace.rationale || '' }}</div>
            </li>
          </ul>
        </section>
      </div>
    </template>
  </section>
</template>

<style scoped>
.cockpit-head { display: flex; justify-content: space-between; gap: 16px; align-items: flex-start; }
.back { font-size: 12px; }
.state-box { display: flex; align-items: center; gap: 8px; background: #fff; border: 1px solid var(--line); border-radius: 8px; padding: 8px 10px; }
.state-box .badge { margin-left: 0; }
.next-action { padding: 10px 12px; background: #eff6ff; border: 1px solid #bfdbfe; border-radius: 8px; }
.plan-link { margin-left: 8px; font-weight: 600; }
.mode-panel { display: flex; justify-content: space-between; gap: 12px; align-items: center; padding: 10px 12px; background: #fff; border: 1px solid var(--line); border-radius: 8px; margin: 10px 0; }
.mode-actions { display: flex; gap: 6px; }
.notice { padding: 8px 10px; background: #ecfdf5; border: 1px solid #a7f3d0; border-radius: 6px; color: #065f46; }
.cockpit-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
.bio-card { background: #fff; border: 1px solid var(--line); border-radius: 8px; padding: 14px; min-width: 0; }
.bio-card h2 { margin: 0 0 10px; font-size: 15px; }
dl { display: grid; grid-template-columns: 90px 1fr; gap: 4px 8px; margin: 0; font-size: 13px; }
dt { color: var(--muted); }
dd { margin: 0; overflow-wrap: anywhere; }
.context { background: #f9fafb; border: 1px solid var(--line); border-radius: 6px; padding: 8px; max-height: 160px; overflow: auto; font-size: 11px; }
.mono { font-family: ui-monospace, SFMono-Regular, Consolas, monospace; }
.node-list, .event-list { list-style: none; padding: 0; margin: 10px 0 0; display: grid; gap: 8px; }
.node-list li { display: flex; gap: 8px; align-items: baseline; }
.bio-table { width: 100%; border-collapse: collapse; font-size: 12px; }
.bio-table th, .bio-table td { text-align: left; padding: 5px 4px; border-bottom: 1px solid var(--line); }
.event-list { font-size: 12px; }
.timeline { position: relative; padding-left: 14px; }
.timeline::before { content: ""; position: absolute; left: 4px; top: 4px; bottom: 4px; width: 1px; background: var(--line); }
.timeline li { position: relative; padding-left: 6px; }
.timeline li::before { content: ""; position: absolute; left: -13px; top: 6px; width: 7px; height: 7px; border-radius: 50%; background: var(--accent); box-shadow: 0 0 0 2px #fff; }
@media (max-width: 800px) { .cockpit-grid { grid-template-columns: 1fr; } }
</style>
