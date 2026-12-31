<script setup lang="ts">
import { computed, ref } from 'vue';
import { bioApi } from '../api/bio';
import { isSameOriginBundleUrl, makeDecision, type Bundle } from '../packageWorkbench';
import ConfirmActionDialog from './ConfirmActionDialog.vue';

const bundle = ref<Bundle | null>(null);
const bundleUrl = ref('');
const error = ref('');
const decisionReason = ref('');
const decisionPayload = ref<Record<string, any> | null>(null);
const loading = ref(false);
const submitting = ref(false);
const recordedEventId = ref('');
const confirmOpen = ref(false);

const profile = computed<Record<string, any>>(() => bundle.value?.profile || {});
const rules = computed<Record<string, any>>(() => bundle.value?.rules || {});
const gate = computed<Record<string, any>>(() => bundle.value?.proposal_gate || {});
const graph = computed<Record<string, any>>(() => bundle.value?.graph || {});
const plan = computed<Record<string, any>>(() => bundle.value?.plan || {});
const compatibility = computed<Record<string, any>>(() => bundle.value?.compatibility || {});
const diagnostics = computed<Record<string, any>>(() => bundle.value?.architecture_diagnostics || {});

function acceptBundle(value: unknown) {
  if (!value || typeof value !== 'object') {
    throw new Error('bundle must be a JSON object');
  }
  bundle.value = value as Bundle;
  decisionPayload.value = null;
  recordedEventId.value = '';
  error.value = '';
}

async function loadFile(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0];
  if (!file) return;
  try {
    acceptBundle(JSON.parse(await file.text()));
  } catch (err) {
    error.value = `bundle parse failed: ${err instanceof Error ? err.message : String(err)}`;
  }
}

async function loadUrl() {
  if (!bundleUrl.value.trim() || loading.value) return;
  loading.value = true;
  error.value = '';
  try {
    if (!isSameOriginBundleUrl(bundleUrl.value, window.location.href)) {
      throw new Error('bundle URL must be same-origin');
    }
    const response = await fetch(new URL(bundleUrl.value, window.location.href).toString(), { cache: 'no-store' });
    if (!response.ok) throw new Error(`bundle request failed: HTTP ${response.status}`);
    acceptBundle(await response.json());
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err);
  } finally {
    loading.value = false;
  }
}

function decide(kind: 'approved' | 'rejected') {
  if (!bundle.value) return;
  const payload = makeDecision(bundle.value, kind, decisionReason.value);
  decisionPayload.value = payload;
  recordedEventId.value = '';
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = 'package-workbench-decision.json';
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 0);
}

async function recordDecision() {
  if (!decisionPayload.value || submitting.value) return;
  confirmOpen.value = false;
  submitting.value = true;
  error.value = '';
  try {
    const result = await bioApi.recordCodeReviewDecision({
      decision: decisionPayload.value,
      bundle: bundle.value,
    });
    recordedEventId.value = result.event_id;
    decisionPayload.value = {
      ...decisionPayload.value,
      persisted_to_audit_chain: true,
    };
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err);
  } finally {
    submitting.value = false;
  }
}

function requestRecordDecision() {
  if (decisionPayload.value && !submitting.value) {
    confirmOpen.value = true;
  }
}
</script>

<template>
  <section class="bio-card package-workbench">
    <div class="work-head">
      <div>
        <h2>Package Workbench</h2>
        <p class="muted">读取 package bundle 查看 profile / graph / rules / gate；决定可先本地预览，再保存为可追溯记录。</p>
      </div>
    </div>
    <div class="loader">
      <label>
        Bundle JSON
        <input type="file" accept=".json,application/json" @change="loadFile">
      </label>
      <label>
        Same-origin URL
        <input v-model="bundleUrl" type="text" placeholder="/path/to/bundle.json">
      </label>
      <button class="btn" :disabled="loading || !bundleUrl.trim()" @click="loadUrl">
        {{ loading ? '加载中…' : '加载 URL' }}
      </button>
    </div>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="!bundle" class="muted">尚未加载 bundle。</p>
    <template v-else>
      <div class="summary">
        <span>package={{ profile.package_name || '' }}</span>
        <span>version={{ profile.version || '' }}</span>
        <span>snapshot={{ profile.snapshot_id || '' }}</span>
        <span>commit={{ profile.commit || '' }}</span>
        <span>digest={{ bundle.bundle_digest || '' }}</span>
      </div>
      <div class="pills">
        <span class="pill" :class="rules.status === 'passed' ? 'pass' : 'fail'">rules={{ rules.status || 'unknown' }}</span>
        <span v-if="Object.keys(gate).length" class="pill" :class="gate.status === 'passed' ? 'pass' : 'fail'">
          gate={{ gate.status || 'unknown' }}; promotion_ready={{ Boolean(gate.promotion_ready) }}
        </span>
        <span v-if="Object.keys(compatibility).length" class="pill">compatibility={{ compatibility.verdict || 'unknown' }}</span>
        <span v-if="Object.keys(diagnostics).length" class="pill">diagnostics={{ diagnostics.available === false ? 'unavailable' : 'available' }}</span>
      </div>
      <details>
        <summary>Profile & rules</summary>
        <pre>{{ JSON.stringify({ profile, rules }, null, 2) }}</pre>
      </details>
      <details>
        <summary>Graph</summary>
        <p class="muted">nodes={{ (graph.nodes || []).length }}; edges={{ (graph.edges || []).length }}</p>
        <pre>{{ JSON.stringify(graph, null, 2) }}</pre>
      </details>
      <details>
        <summary>Plan & compatibility</summary>
        <pre>{{ JSON.stringify({ plan, compatibility }, null, 2) }}</pre>
      </details>
      <details>
        <summary>Proposal gate & architecture diagnostics</summary>
        <pre>{{ JSON.stringify({ proposal_gate: gate, architecture_diagnostics: diagnostics }, null, 2) }}</pre>
      </details>
      <div class="decision">
        <label>
          Decision reason
          <input v-model="decisionReason" type="text" placeholder="review note">
        </label>
        <div class="decision-actions">
          <button class="btn" @click="decide('approved')">Approve preview</button>
          <button class="btn" @click="decide('rejected')">Reject preview</button>
          <button class="btn" :disabled="!decisionPayload || submitting" @click="requestRecordDecision">
            {{ submitting ? '保存中…' : '保存决定' }}
          </button>
        </div>
        <p v-if="decisionPayload" class="muted">
          <template v-if="recordedEventId">已保存为可追溯记录：{{ recordedEventId }}</template>
          <template v-else>本地决定 JSON 已生成；尚未保存为可追溯记录。</template>
        </p>
        <pre v-if="decisionPayload">{{ JSON.stringify(decisionPayload, null, 2) }}</pre>
      </div>
    </template>

    <ConfirmActionDialog
      :open="confirmOpen"
      title="保存评审决定"
      summary="将把这次代码能力评审决定保存为可追溯记录。"
      object-label="Package"
      :object-id="`${String(profile.package_name || '')}@${String(profile.version || '')}`"
      why="代码能力评审决定会影响后续发布和运行，需要你确认保存。"
      :recorded="['你的身份与决定结果', 'package / version / snapshot', 'bundle digest', '原因与确认时间']"
      visibility="当前工作区内可见；具体查看权限仍由系统授权决定。"
      cancel-effect="不会保存这次决定到可追溯记录，已生成的本地预览仍可调整。"
      confirm-label="确认保存决定"
      :busy="submitting"
      @confirm="recordDecision"
      @cancel="confirmOpen = false"
    />
  </section>
</template>

<style scoped>
.work-head { display: flex; justify-content: space-between; gap: 16px; align-items: flex-start; }
.package-workbench { display: grid; gap: 10px; }
.package-workbench h2 { margin: 0 0 4px; font-size: 15px; }
.loader { display: flex; flex-wrap: wrap; gap: 8px; align-items: flex-end; }
.loader label { flex: 1 1 220px; }
label { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: var(--muted); margin-bottom: 8px; }
input { border: 1px solid var(--line); border-radius: 6px; padding: 6px; font: inherit; }
.summary { display: flex; flex-wrap: wrap; gap: 8px; font-size: 12px; overflow-wrap: anywhere; }
.pills { display: flex; flex-wrap: wrap; gap: 6px; }
.pill { border: 1px solid var(--line); border-radius: 999px; padding: 2px 8px; font-size: 11px; }
.pill.pass { border-color: #a7f3d0; background: #ecfdf5; color: #065f46; }
.pill.fail { border-color: #fecaca; background: #fef2f2; color: #991b1b; }
details { border-top: 1px solid var(--line); padding-top: 8px; }
summary { cursor: pointer; font-size: 13px; }
pre { background: #f9fafb; border: 1px solid var(--line); border-radius: 6px; padding: 8px; max-height: 240px; overflow: auto; font-size: 11px; }
.decision { border-top: 1px solid var(--line); padding-top: 10px; }
.decision-actions { display: flex; gap: 8px; }
.error { color: #b91c1c; }
</style>
