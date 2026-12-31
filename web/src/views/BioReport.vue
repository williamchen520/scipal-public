<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { useRoute } from 'vue-router';
import { bioApi, type BioCase, type BioReport, type BioReview } from '../api/bio';
import ConfirmActionDialog from '../components/ConfirmActionDialog.vue';

const route = useRoute();
const caseId = computed(() => String(route.params.case_id || ''));
const bioCase = ref<BioCase | null>(null);
const reports = ref<BioReport[]>([]);
const selectedId = ref('');
const selected = ref<BioReport | null>(null);
const reviews = ref<BioReview[]>([]);
const loading = ref(true);
const busy = ref(false);
const error = ref('');
const notice = ref('');
const reason = ref('');
const confirmOpen = ref(false);

const sectionEntries = computed(() => Object.entries(selected.value?.sections || {}));
const canReview = computed(() => selected.value && selected.value.status !== 'signed');
const canSign = computed(() => selected.value?.status === 'reviewed');

async function load() {
  loading.value = true;
  error.value = '';
  try {
    const [caseRow, page] = await Promise.all([bioApi.getCase(caseId.value), bioApi.listReports(caseId.value)]);
    bioCase.value = caseRow;
    reports.value = page.reports || [];
    if (!reports.value.some((report) => report.report_id === selectedId.value)) {
      selectedId.value = reports.value[0]?.report_id || '';
    }
    if (selectedId.value) {
      const [report, reviewPage] = await Promise.all([
        bioApi.getReport(selectedId.value),
        bioApi.listReportReviews(selectedId.value),
      ]);
      selected.value = report;
      reviews.value = reviewPage.reviews || [];
    } else {
      selected.value = null;
      reviews.value = [];
    }
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  } finally {
    loading.value = false;
  }
}

async function createDraft() {
  if (!bioCase.value || busy.value) return;
  busy.value = true;
  error.value = '';
  try {
    const created = await bioApi.createReport({
      case_id: caseId.value,
      sections: { question: bioCase.value.objective || '', methods: '', findings: '', limitations: '', next_steps: '' },
    });
    selectedId.value = created.report_id;
    notice.value = '报告草稿已创建';
    await load();
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  } finally {
    busy.value = false;
  }
}

async function chooseReport(reportId: string) {
  selectedId.value = reportId;
  await load();
}

async function submitReview(verdict: string) {
  if (!selected.value || busy.value) return;
  busy.value = true;
  error.value = '';
  notice.value = '';
  try {
    await bioApi.reviewReport(selected.value.report_id, { verdict, next_action: reason.value.trim() });
    reason.value = '';
    notice.value = verdict === 'supported' ? 'Review 通过，报告进入 reviewed' : 'Review 已记录';
    await load();
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  } finally {
    busy.value = false;
  }
}

async function signoff() {
  if (!selected.value || busy.value) return;
  confirmOpen.value = false;
  busy.value = true;
  error.value = '';
  notice.value = '';
  try {
    await bioApi.signoffReport(selected.value.report_id);
    notice.value = '报告已签字';
    await load();
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  } finally {
    busy.value = false;
  }
}

function openSignoffConfirm() {
  if (selected.value?.status === 'reviewed' && !busy.value) {
    confirmOpen.value = true;
  }
}

function statusLabel(status?: string) {
  const labels: Record<string, string> = {
    draft: '草稿',
    reviewed: '已复核',
    signed: '已签署',
  };
  return labels[status || ''] || status || '—';
}

onMounted(load);
</script>

<template>
  <section class="bio-page">
    <p v-if="loading" class="muted" aria-live="polite">加载 Report…</p>
    <p v-else-if="error" class="error" role="alert">{{ error }}</p>
    <template v-else>
      <div class="report-head">
        <div>
          <RouterLink class="back" :to="`/bio/cases/${encodeURIComponent(caseId)}`">← Case Cockpit</RouterLink>
          <h1>Report / Review / Signoff</h1>
          <p class="muted">{{ bioCase?.title || caseId }} · 报告必须 reviewed 后才能 human signoff</p>
        </div>
        <button class="btn btn-primary" :disabled="busy || Boolean(selected)" @click="createDraft">创建报告草稿</button>
      </div>

      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <p v-if="notice" class="notice">{{ notice }}</p>

      <p v-if="!reports.length" class="empty">还没有报告。可以先创建草稿；内容应由结构化 evidence/run/artifact 生成。</p>
      <div v-else class="report-grid">
        <aside class="bio-card">
          <h2>报告版本</h2>
          <button v-for="report in reports" :key="report.report_id" class="version-row" :class="{ active: report.report_id === selectedId }" @click="chooseReport(report.report_id)">
            <strong>r{{ report.revision }}</strong>
            <span class="badge">{{ statusLabel(report.status) }}</span>
            <code>{{ report.report_id }}</code>
          </button>
        </aside>

        <section v-if="selected" class="bio-card">
          <div class="report-title">
            <div>
              <h2>{{ selected.report_id }} · r{{ selected.revision }}</h2>
              <p class="muted">状态：<span class="badge">{{ statusLabel(selected.status) }}</span></p>
            </div>
            <button class="btn btn-primary" :disabled="busy || !canSign" @click="openSignoffConfirm">确认签署报告</button>
          </div>
          <p v-if="selected.status === 'signed'" class="hint ok">已由 {{ selected.human_signoff || 'human' }} 签字。签名报告不可修改。</p>
          <p v-else-if="selected.status === 'reviewed'" class="hint">Review 已通过；等待人工签字。</p>
          <p v-else class="hint">草稿状态：先 review，再 signoff。</p>

          <h3>Sections</h3>
          <div class="sections">
            <div v-for="[key, value] in sectionEntries" :key="key" class="section">
              <strong>{{ key }}</strong>
              <p>{{ value || '—' }}</p>
            </div>
            <p v-if="!sectionEntries.length" class="muted">没有报告 sections。</p>
          </div>

          <h3>Evidence</h3>
          <details class="json-block" open>
            <summary>Evidence refs ({{ (selected.evidence_refs || []).length }})</summary>
            <pre class="json">{{ JSON.stringify(selected.evidence_refs || [], null, 2) }}</pre>
          </details>
          <h3>Artifacts</h3>
          <details class="json-block" open>
            <summary>Artifacts ({{ (selected.artifact_refs || []).length }})</summary>
            <pre class="json">{{ JSON.stringify(selected.artifact_refs || [], null, 2) }}</pre>
          </details>
          <h3>Runs</h3>
          <details class="json-block" open>
            <summary>Runs ({{ (selected.run_ids || []).length }})</summary>
            <pre class="json">{{ JSON.stringify(selected.run_ids || [], null, 2) }}</pre>
          </details>

          <h3>Review</h3>
          <textarea v-model="reason" rows="2" placeholder="review note / next action"></textarea>
          <div class="action-row">
            <button class="btn" :disabled="busy || !canReview" @click="submitReview('supported')">通过</button>
            <button class="btn" :disabled="busy || !canReview" @click="submitReview('needs_work')">需修改</button>
            <button class="btn btn-danger" :disabled="busy || !canReview" @click="submitReview('refuted')">反驳</button>
          </div>
          <ul v-if="reviews.length" class="event-list">
            <li v-for="review in reviews" :key="review.review_id">
              <span class="badge">{{ review.verdict }}</span>
              <span>{{ review.next_action || '' }}</span>
            </li>
          </ul>
        </section>
      </div>
    </template>

    <ConfirmActionDialog
      :open="confirmOpen"
      title="签署报告"
      summary="签署后报告状态变为 signed，签名报告不可修改。"
      object-label="BioReport"
      :object-id="selected ? `${selected.report_id} · r${selected.revision}` : ''"
      why="这是报告的最终人工签字，会作为正式结果进入来源记录。"
      :recorded="['你的身份与签字结果', '报告 ID 与版本', '确认时间', '报告来源 / 证据引用']"
      visibility="当前工作区内可见；具体查看权限仍由系统授权决定。"
      cancel-effect="报告保持 reviewed，不产生签字，也不会进入正式签署状态。"
      confirm-label="确认签署报告"
      :busy="busy"
      @confirm="signoff"
      @cancel="confirmOpen = false"
    />
  </section>
</template>

<style scoped>
.report-head { display: flex; justify-content: space-between; gap: 16px; align-items: flex-start; flex-wrap: wrap; }
.report-grid { display: grid; grid-template-columns: 240px minmax(0, 1fr); gap: 12px; align-items: start; }
.bio-card { background: #fff; border: 1px solid var(--line); border-radius: 8px; padding: 14px; min-width: 0; }
.bio-card h2 { margin: 0 0 10px; font-size: 15px; }
.version-row { display: grid; grid-template-columns: auto 1fr; gap: 4px 8px; text-align: left; border: 1px solid var(--line); background: #fff; border-radius: 6px; padding: 8px; margin-bottom: 6px; cursor: pointer; }
.version-row.active { border-color: var(--accent); background: #eff6ff; }
.version-row code { grid-column: 1 / -1; font-size: 11px; overflow-wrap: anywhere; }
.report-title { display: flex; justify-content: space-between; gap: 12px; align-items: flex-start; flex-wrap: wrap; }
.hint { padding: 8px 10px; background: #fffbeb; border: 1px solid #fde68a; border-radius: 6px; font-size: 13px; }
.hint.ok { background: #ecfdf5; border-color: #a7f3d0; }
.sections { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 8px; }
.section { border: 1px solid var(--line); border-radius: 6px; padding: 8px; }
.section p { margin: 5px 0 0; white-space: pre-wrap; overflow-wrap: anywhere; }
.json { background: #f9fafb; border: 1px solid var(--line); border-radius: 6px; padding: 8px; max-height: 200px; overflow: auto; font-size: 11px; margin: 0; }
.json-block { border: 1px solid var(--line); border-radius: 6px; margin: 6px 0; background: #fff; }
.json-block summary { cursor: pointer; padding: 7px 9px; font-size: 12px; color: var(--muted); }
.json-block .json { border: 0; border-top: 1px solid var(--line); border-radius: 0 0 6px 6px; }
h3 { margin: 14px 0 6px; font-size: 13px; }
textarea { width: 100%; border: 1px solid var(--line); border-radius: 6px; padding: 6px; font: inherit; }
.action-row { display: flex; gap: 6px; margin: 8px 0; }
.event-list { list-style: none; padding: 0; margin: 8px 0 0; display: grid; gap: 6px; font-size: 12px; }
.empty { padding: 24px; background: #fff; border: 1px dashed var(--line); border-radius: 8px; color: var(--muted); }
.notice { padding: 8px 10px; background: #ecfdf5; border: 1px solid #a7f3d0; border-radius: 6px; color: #065f46; }
.btn-primary { background: var(--accent); color: #fff; border-color: var(--accent); }
@media (max-width: 800px) { .report-grid { grid-template-columns: 1fr; } }
</style>
