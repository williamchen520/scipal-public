<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { bioApi, type BioCodeWorkspace, type BioDerivation, type BioToolRelease } from '../api/bio';
import ConfirmActionDialog from '../components/ConfirmActionDialog.vue';
import PackageWorkbenchPanel from '../components/PackageWorkbenchPanel.vue';

const workspaces = ref<BioCodeWorkspace[]>([]);
const selectedWorkspaceId = ref('');
const derivations = ref<BioDerivation[]>([]);
const releases = ref<BioToolRelease[]>([]);
const loading = ref(true);
const busy = ref(false);
const error = ref('');
const notice = ref('');
const showWorkspace = ref(false);
const baseSnapshotId = ref('');
const baseToolRelease = ref('');
const patchText = ref('');
const testsText = ref('[]');
const derivationStatus = ref('not_run');
const sbomText = ref('{"bomFormat":"CycloneDX","components":[]}');
const derivationNotes = ref('');
const toolId = ref('');
const version = ref('1.0.0');
const toolName = ref('');
const engineRef = ref('');
const imageDigest = ref('');
const containerImage = ref('');
const license = ref('');
const releaseToApprove = ref<BioToolRelease | null>(null);

const selectedWorkspace = computed(() => workspaces.value.find((item) => item.code_workspace_id === selectedWorkspaceId.value) || null);
const selectedDerivation = computed(() => derivations.value[0] || null);

async function load() {
  loading.value = true;
  error.value = '';
  try {
    const [workspacePage, releasePage] = await Promise.all([bioApi.listCodeWorkspaces(), bioApi.listToolReleases()]);
    workspaces.value = workspacePage.code_workspaces || [];
    releases.value = releasePage.tool_releases || [];
    if (!workspaces.value.some((item) => item.code_workspace_id === selectedWorkspaceId.value)) {
      selectedWorkspaceId.value = workspaces.value[0]?.code_workspace_id || '';
    }
    await loadDerivations();
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  } finally {
    loading.value = false;
  }
}

async function loadDerivations() {
  if (!selectedWorkspaceId.value) {
    derivations.value = [];
    return;
  }
  derivations.value = (await bioApi.listDerivations(selectedWorkspaceId.value)).derivations || [];
}

async function selectWorkspace(id: string) {
  selectedWorkspaceId.value = id;
  await loadDerivations();
}

async function createWorkspace() {
  if (!baseSnapshotId.value.trim() || busy.value) return;
  busy.value = true;
  error.value = '';
  try {
    const created = await bioApi.createCodeWorkspace({
      base_snapshot_id: baseSnapshotId.value.trim(),
      base_tool_release: baseToolRelease.value.trim(),
    });
    selectedWorkspaceId.value = created.code_workspace_id;
    showWorkspace.value = false;
    notice.value = 'CodeWorkspace 已创建；DSH 可在此工作区修改代码';
    await load();
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  } finally {
    busy.value = false;
  }
}

async function createDerivation() {
  if (!selectedWorkspaceId.value || !patchText.value.trim() || busy.value) return;
  let tests: unknown;
  let sbom: unknown;
  try {
    tests = JSON.parse(testsText.value || '[]');
    sbom = JSON.parse(sbomText.value || '{}');
  } catch (e) {
    error.value = `tests/SBOM JSON 无法解析: ${e instanceof Error ? e.message : String(e)}`;
    return;
  }
  busy.value = true;
  error.value = '';
  notice.value = '';
  try {
    await bioApi.createDerivation(selectedWorkspaceId.value, {
      patch: patchText.value,
      tests,
      test_status: derivationStatus.value,
      sbom,
      notes: derivationNotes.value,
    });
    patchText.value = '';
    notice.value = 'CodeDerivation 已记录为 candidate';
    await loadDerivations();
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  } finally {
    busy.value = false;
  }
}

async function createRelease() {
  if (!selectedDerivation.value || !toolId.value.trim() || !version.value.trim() || busy.value) return;
  busy.value = true;
  error.value = '';
  notice.value = '';
  try {
    await bioApi.createToolRelease({
      derivation_id: selectedDerivation.value.derivation_id,
      tool_id: toolId.value.trim(),
      version: version.value.trim(),
      name: toolName.value.trim() || toolId.value.trim(),
      engine_ref: engineRef.value.trim(),
      image_digest: imageDigest.value.trim(),
      container_image: containerImage.value.trim(),
      license: license.value.trim(),
    });
    notice.value = 'ToolRelease draft 已创建；等待你确认';
    await load();
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  } finally {
    busy.value = false;
  }
}

function requestApproveRelease(release: BioToolRelease) {
  if (!busy.value && release.release_status === 'draft') {
    releaseToApprove.value = release;
  }
}

async function approveRelease() {
  const release = releaseToApprove.value;
  if (!release || busy.value) return;
  releaseToApprove.value = null;
  busy.value = true;
  error.value = '';
  notice.value = '';
  try {
    await bioApi.approveToolRelease(release.tool_id, release.version);
    notice.value = `ToolRelease ${release.tool_id}@${release.version} 已批准`;
    await load();
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  } finally {
    busy.value = false;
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
    <div class="work-head">
      <div>
        <h1>Code Workbench</h1>
        <p class="muted">CodeWorkspace → CodeDerivation → ToolRelease；DSH 负责编辑与测试，浏览器不直接改生产代码。</p>
      </div>
      <div class="work-actions">
        <a class="btn" href="/hero-case.html">Hero Case</a>
        <button class="btn btn-primary" @click="showWorkspace = !showWorkspace">新建 CodeWorkspace</button>
      </div>
    </div>

    <p v-if="loading" class="muted" aria-live="polite">加载 Code Workbench…</p>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="notice" class="notice">{{ notice }}</p>

    <section v-if="showWorkspace" class="bio-card editor">
      <h2>新建 CodeWorkspace</h2>
      <label>Base CodeSnapshot ID<input v-model="baseSnapshotId" placeholder="snap_..." /></label>
      <label>Base ToolRelease（可选）<input v-model="baseToolRelease" placeholder="scanpy@1.10.0" /></label>
      <button class="btn btn-primary" :disabled="busy || !baseSnapshotId.trim()" @click="createWorkspace">创建</button>
    </section>

    <div class="work-grid">
      <aside class="bio-card">
        <h2>Workspaces</h2>
        <p v-if="!workspaces.length" class="muted">还没有 CodeWorkspace。</p>
        <button v-for="workspace in workspaces" :key="workspace.code_workspace_id" class="version-row" :class="{ active: workspace.code_workspace_id === selectedWorkspaceId }" @click="selectWorkspace(workspace.code_workspace_id)">
          <strong>{{ short(workspace.code_workspace_id) }}</strong>
          <span class="badge">{{ workspace.status }}</span>
          <span class="muted mono">{{ workspace.base_snapshot_id }}</span>
        </button>
        <p v-if="selectedWorkspace" class="muted path">path: {{ selectedWorkspace.workspace_path }}</p>
      </aside>

      <main class="work-main">
        <section class="bio-card">
          <h2>New Derivation</h2>
          <p class="muted">从 DSH 工作区提交 patch / test / SBOM 记录；只进入 candidate。</p>
          <label>Patch<textarea v-model="patchText" rows="7" spellcheck="false" placeholder="--- a/... +++ b/..."></textarea></label>
          <div class="form-row">
            <label>Test status
              <select v-model="derivationStatus">
                <option value="not_run">not_run</option>
                <option value="passed">passed</option>
                <option value="failed">failed</option>
              </select>
            </label>
            <label>Tests JSON<textarea v-model="testsText" rows="3" spellcheck="false"></textarea></label>
            <label>SBOM JSON<textarea v-model="sbomText" rows="3" spellcheck="false"></textarea></label>
          </div>
          <label>Notes<input v-model="derivationNotes" /></label>
          <button class="btn btn-primary" :disabled="busy || !selectedWorkspaceId || !patchText.trim()" @click="createDerivation">提交 Derivation</button>
        </section>

        <section class="bio-card">
          <h2>Derivations</h2>
          <p v-if="!derivations.length" class="muted">暂无 derivation。</p>
          <div v-for="derivation in derivations" :key="derivation.derivation_id" class="derivation">
            <div class="derivation-head">
              <code>{{ short(derivation.derivation_id) }}</code>
              <span class="badge">{{ derivation.status }}</span>
              <span class="badge">{{ derivation.test_status }}</span>
            </div>
            <div class="muted mono">patch {{ short(derivation.patch_hash, 26) }} · snapshot {{ derivation.base_snapshot_id }}</div>
            <pre class="diff">{{ derivation.patch }}</pre>
          </div>
        </section>

        <section v-if="selectedDerivation" class="bio-card">
          <h2>Create ToolRelease from {{ short(selectedDerivation.derivation_id) }}</h2>
          <p v-if="selectedDerivation.test_status !== 'passed'" class="hint">测试尚未通过；创建 draft 后也不能直接运行。</p>
          <div class="form-row">
            <label>Tool ID<input v-model="toolId" placeholder="scanpy.qc" /></label>
            <label>Version<input v-model="version" placeholder="1.0.0" /></label>
            <label>Name<input v-model="toolName" /></label>
            <label>Engine ref<input v-model="engineRef" placeholder="nextflow:...@..." /></label>
            <label>Image digest<input v-model="imageDigest" placeholder="sha256:..." /></label>
            <label>Container image<input v-model="containerImage" placeholder="repo@sha256:..." /></label>
            <label>License<input v-model="license" placeholder="MIT" /></label>
          </div>
          <button class="btn btn-primary" :disabled="busy || !toolId.trim() || !version.trim()" @click="createRelease">创建 draft release</button>
        </section>

        <section class="bio-card">
          <h2>Tool Releases</h2>
          <p v-if="!releases.length" class="muted">暂无 release。</p>
          <div v-for="release in releases" :key="`${release.tool_id}@${release.version}`" class="release-row">
            <div>
              <strong>{{ release.tool_id }}@{{ release.version }}</strong>
              <span class="badge">{{ release.release_status }}</span>
              <span class="badge">{{ release.status }}</span>
              <div class="muted mono">{{ release.image_digest }}</div>
            </div>
            <button v-if="release.release_status === 'draft'" class="btn btn-primary" :disabled="busy" @click="requestApproveRelease(release)">确认批准</button>
            <span v-else-if="release.release_status === 'approved'" class="muted">由 {{ release.approved_by || 'human' }} 批准</span>
          </div>
        </section>

        <PackageWorkbenchPanel />
      </main>
    </div>

    <ConfirmActionDialog
      :open="Boolean(releaseToApprove)"
      title="批准 ToolRelease"
      summary="批准后该发布版本可被计划和运行引用；这一步会产生正式确认记录。"
      object-label="ToolRelease"
      :object-id="releaseToApprove ? `${releaseToApprove.tool_id}@${releaseToApprove.version}` : ''"
      why="代码能力进入正式发布前需要你确认版本、镜像摘要与发布来源。"
      :recorded="['你的身份与确认结果', 'ToolRelease ID 与版本', '镜像摘要 / 发布来源', '确认时间']"
      visibility="当前工作区内可见；具体查看权限仍由系统授权决定。"
      cancel-effect="该 ToolRelease 保持 draft，不能被计划或运行引用。"
      confirm-label="确认批准发布"
      :busy="busy"
      @confirm="approveRelease"
      @cancel="releaseToApprove = null"
    />
  </section>
</template>

<style scoped>
.work-head { display: flex; justify-content: space-between; gap: 16px; align-items: flex-start; }
.work-actions { display: flex; gap: 8px; align-items: center; }
.work-grid { display: grid; grid-template-columns: 260px minmax(0, 1fr); gap: 12px; align-items: start; }
.work-main { display: grid; gap: 12px; }
.bio-card { background: #fff; border: 1px solid var(--line); border-radius: 8px; padding: 14px; min-width: 0; }
.bio-card h2 { margin: 0 0 10px; font-size: 15px; }
.version-row { display: grid; grid-template-columns: auto 1fr; gap: 4px 8px; text-align: left; border: 1px solid var(--line); background: #fff; border-radius: 6px; padding: 8px; margin-bottom: 6px; cursor: pointer; }
.version-row.active { border-color: var(--accent); background: #eff6ff; }
.version-row .mono { grid-column: 1 / -1; font-size: 11px; overflow-wrap: anywhere; }
.path { font-size: 11px; overflow-wrap: anywhere; }
label { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: var(--muted); margin-bottom: 8px; }
input, select, textarea { border: 1px solid var(--line); border-radius: 6px; padding: 6px; font: inherit; }
textarea { width: 100%; font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 12px; }
.form-row { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
.derivation { border-top: 1px solid var(--line); padding-top: 10px; margin-top: 10px; }
.derivation-head { display: flex; gap: 6px; align-items: center; }
.diff { background: #f9fafb; border: 1px solid var(--line); border-radius: 6px; padding: 8px; max-height: 160px; overflow: auto; font-size: 11px; }
.release-row { display: flex; justify-content: space-between; gap: 12px; align-items: center; border-top: 1px solid var(--line); padding: 10px 0; }
.release-row .mono { font-size: 11px; overflow-wrap: anywhere; }
.hint { padding: 8px 10px; background: #fffbeb; border: 1px solid #fde68a; border-radius: 6px; font-size: 13px; }
.notice { padding: 8px 10px; background: #ecfdf5; border: 1px solid #a7f3d0; border-radius: 6px; color: #065f46; }
.editor { margin: 12px 0; }
.btn-primary { background: var(--accent); color: #fff; border-color: var(--accent); }
@media (max-width: 800px) { .work-grid { grid-template-columns: 1fr; } .form-row { grid-template-columns: 1fr; } }
</style>
