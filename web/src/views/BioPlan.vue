<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { useRoute } from 'vue-router';
import { bioApi, type BioCase, type BioTaskGraph } from '../api/bio';
import ConfirmActionDialog from '../components/ConfirmActionDialog.vue';

const route = useRoute();
const caseId = computed(() => String(route.params.case_id || ''));
const bioCase = ref<BioCase | null>(null);
const graphs = ref<BioTaskGraph[]>([]);
const selectedId = ref('');
const loading = ref(true);
const error = ref('');
const busy = ref(false);
const creating = ref(false);
const graphText = ref('');
const confirmOpen = ref(false);

const selected = computed(() => graphs.value.find((graph) => graph.task_graph_id === selectedId.value) || null);
const nodes = computed(() => selected.value?.graph?.nodes || []);
const edges = computed(() => selected.value?.graph?.edges || []);
const defaultGraph = {
  nodes: [
    { node_id: 'qc', kind: 'tool_call', gate: 'parameter_set' },
    { node_id: 'qc_review', kind: 'human_gate', gate: 'result_acceptance' },
  ],
  edges: [{ from: 'qc', to: 'qc_review', type: 'serial' }],
};

async function load() {
  loading.value = true;
  error.value = '';
  try {
    const [caseRow, page] = await Promise.all([bioApi.getCase(caseId.value), bioApi.listTaskGraphs(caseId.value)]);
    bioCase.value = caseRow;
    graphs.value = page.task_graphs || [];
    if (!graphs.value.some((graph) => graph.task_graph_id === selectedId.value)) {
      selectedId.value = graphs.value[0]?.task_graph_id || '';
    }
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  } finally {
    loading.value = false;
  }
}

function selectGraph(taskGraphId: string) {
  selectedId.value = taskGraphId;
  creating.value = false;
}

function openNewGraph() {
  graphText.value = JSON.stringify(defaultGraph, null, 2);
  creating.value = true;
}

async function createGraph() {
  if (!graphText.value.trim() || busy.value) return;
  let graph: unknown;
  try {
    graph = JSON.parse(graphText.value);
  } catch (e) {
    error.value = `graph JSON 无法解析: ${e instanceof Error ? e.message : String(e)}`;
    return;
  }
  busy.value = true;
  error.value = '';
  try {
    const created = await bioApi.createTaskGraph(caseId.value, { graph });
    selectedId.value = created.task_graph_id;
    creating.value = false;
    await load();
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  } finally {
    busy.value = false;
  }
}

async function approve() {
  if (!selected.value || busy.value) return;
  confirmOpen.value = false;
  busy.value = true;
  error.value = '';
  try {
    await bioApi.approveTaskGraph(selected.value.task_graph_id);
    await load();
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  } finally {
    busy.value = false;
  }
}

function openApproveConfirm() {
  if (selected.value?.status === 'awaiting_review' && !busy.value) {
    confirmOpen.value = true;
  }
}

function statusLabel(status?: string) {
  const labels: Record<string, string> = {
    draft: '草稿',
    awaiting_review: '待你确认',
    approved: '已批准',
    rejected: '已拒绝',
  };
  return labels[status || ''] || status || '—';
}

function short(value: string | null | undefined, n = 24) {
  const text = value == null || value === '' ? '—' : String(value);
  return text.length > n ? `${text.slice(0, n)}…` : text;
}
onMounted(load);
</script>

<template>
  <section class="bio-page">
    <p v-if="loading" class="muted" aria-live="polite">加载 TaskGraph…</p>
    <p v-else-if="error" class="error" role="alert">{{ error }}</p>
    <template v-else-if="bioCase">
      <div class="plan-head">
        <div>
          <RouterLink class="back" :to="`/bio/cases/${encodeURIComponent(caseId)}`">← Case Cockpit</RouterLink>
          <h1>Plan / TaskGraph</h1>
          <p class="muted">{{ bioCase.title || caseId }} · 批准计划后才能启动 run</p>
        </div>
        <button class="btn btn-primary" @click="openNewGraph">新建计划版本</button>
      </div>

      <p v-if="!graphs.length" class="empty">还没有 TaskGraph。先创建一个版本并提交审批。</p>

      <div v-else class="plan-grid">
        <aside class="bio-card versions">
          <h2>计划版本</h2>
          <button v-for="graph in graphs" :key="graph.task_graph_id" class="version-row" :class="{ active: graph.task_graph_id === selectedId }" @click="selectGraph(graph.task_graph_id)">
            <strong>v{{ graph.version }}</strong>
            <span class="badge">{{ statusLabel(graph.status) }}</span>
            <code>{{ short(graph.plan_hash) }}</code>
          </button>
        </aside>

        <section v-if="selected" class="bio-card">
          <div class="plan-title">
            <div>
              <h2>{{ selected.task_graph_id }} · v{{ selected.version }}</h2>
              <p class="muted">plan_hash <code>{{ selected.plan_hash }}</code></p>
            </div>
            <button class="btn btn-primary" :disabled="busy || selected.status !== 'awaiting_review'" @click="openApproveConfirm">
              {{ selected.status === 'approved' ? '已批准' : '确认批准计划' }}
            </button>
          </div>
          <p v-if="selected.status === 'awaiting_review'" class="hint">这一步会记录你的确认，需要你亲自批准。</p>
          <p v-else-if="selected.status === 'approved'" class="hint ok">已由 {{ selected.approved_by || 'human' }} 批准{{ selected.approved_at ? ' · ' + selected.approved_at : '' }}</p>

          <h3>Nodes</h3>
          <div class="node-grid">
            <div v-for="node in nodes" :key="node.node_id" class="node">
              <div><code>{{ node.node_id }}</code> <span class="badge">{{ node.kind || 'node' }}</span></div>
              <div class="muted">{{ node.tool_release_id || 'no tool release' }}<span v-if="node.gate"> · gate: {{ node.gate }}</span></div>
            </div>
            <p v-if="!nodes.length" class="muted">这个 graph 没有 nodes。</p>
          </div>

          <h3>Edges</h3>
          <ul class="edge-list">
            <li v-for="(edge, index) in edges" :key="index">
              <code>{{ edge.from }}</code> → <code>{{ edge.to }}</code>
              <span class="muted"> · {{ edge.type || 'serial' }}</span>
            </li>
            <li v-if="!edges.length" class="muted">没有 edges。</li>
          </ul>
        </section>
      </div>

      <section v-if="creating" class="bio-card editor">
        <h2>新建计划版本</h2>
        <p class="muted">原型阶段使用 JSON 编辑 TaskGraph；后续可替换为节点画布。</p>
        <textarea v-model="graphText" rows="16" spellcheck="false"></textarea>
        <div class="editor-actions">
          <button class="btn btn-primary" :disabled="busy" @click="createGraph">提交新版本</button>
          <button class="btn" @click="creating = false">取消</button>
        </div>
      </section>
    </template>

    <ConfirmActionDialog
      :open="confirmOpen"
      title="批准 TaskGraph"
      summary="批准后该计划可以进入运行；这一步会产生一条正式确认记录。"
      object-label="TaskGraph"
      :object-id="selected ? `${selected.task_graph_id} · v${selected.version}` : ''"
      why="计划批准控制 run 是否可以开始，需要你确认计算计划及其版本。"
      :recorded="['你的身份与确认结果', 'TaskGraph 对象与版本', 'plan hash', '确认时间', '来源 / 决策记录']"
      visibility="当前工作区内可见；具体查看权限仍由系统授权决定。"
      cancel-effect="不会批准该计划，也不会启动任何 run。"
      confirm-label="确认批准计划"
      :busy="busy"
      @confirm="approve"
      @cancel="confirmOpen = false"
    />
  </section>
</template>

<style scoped>
.plan-head { display: flex; justify-content: space-between; gap: 16px; align-items: flex-start; }
.plan-grid { display: grid; grid-template-columns: 240px minmax(0, 1fr); gap: 12px; align-items: start; }
.bio-card { background: #fff; border: 1px solid var(--line); border-radius: 8px; padding: 14px; min-width: 0; }
.versions { display: grid; gap: 6px; }
.version-row { display: grid; grid-template-columns: auto 1fr; gap: 4px 8px; text-align: left; border: 1px solid var(--line); background: #fff; border-radius: 6px; padding: 8px; cursor: pointer; }
.version-row.active { border-color: var(--accent); background: #eff6ff; }
.version-row code { grid-column: 1 / -1; font-size: 11px; overflow-wrap: anywhere; }
.plan-title { display: flex; justify-content: space-between; gap: 12px; align-items: flex-start; }
.plan-title h2 { margin: 0 0 4px; }
.hint { padding: 8px 10px; background: #fffbeb; border: 1px solid #fde68a; border-radius: 6px; font-size: 13px; }
.hint.ok { background: #ecfdf5; border-color: #a7f3d0; }
.node-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 8px; }
.node { border: 1px solid var(--line); border-radius: 6px; padding: 8px; }
.edge-list { padding-left: 18px; }
.editor { margin-top: 12px; }
.editor textarea { width: 100%; font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 12px; border: 1px solid var(--line); border-radius: 6px; padding: 8px; }
.editor-actions { display: flex; gap: 8px; margin-top: 8px; }
.empty { padding: 24px; background: #fff; border: 1px dashed var(--line); border-radius: 8px; color: var(--muted); }
.btn-primary { background: var(--accent); color: #fff; border-color: var(--accent); }
@media (max-width: 800px) { .plan-grid { grid-template-columns: 1fr; } }
</style>
