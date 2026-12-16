<script setup lang="ts">
import { onMounted, ref } from 'vue';
import { bioApi, type BioDataAsset, type BioSite } from '../api/bio';

const sites = ref<BioSite[]>([]);
const assets = ref<BioDataAsset[]>([]);
const loading = ref(true);
const busy = ref(false);
const error = ref('');
const notice = ref('');
const showSite = ref(false);
const showAsset = ref(false);
const siteId = ref('');
const siteKind = ref('workstation');
const runnerKind = ref('local');
const trustZone = ref('local');
const assetId = ref('');
const assetSiteId = ref('');
const assetPath = ref('');
const dataClass = ref('public');
const assetSha = ref('');

async function load() {
  loading.value = true;
  error.value = '';
  try {
    const [sitePage, assetPage] = await Promise.all([bioApi.listSites(), bioApi.listDataAssets()]);
    sites.value = sitePage.sites || [];
    assets.value = assetPage.data_assets || [];
    if (!assetSiteId.value) assetSiteId.value = sites.value[0]?.site_id || '';
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  } finally {
    loading.value = false;
  }
}

async function createSite() {
  if (!siteId.value.trim() || busy.value) return;
  busy.value = true;
  error.value = '';
  try {
    await bioApi.createSite({
      site_id: siteId.value.trim(),
      kind: siteKind.value,
      runner_kind: runnerKind.value,
      trust_zone: trustZone.value.trim() || 'local',
    });
    showSite.value = false;
    siteId.value = '';
    notice.value = 'Site 已登记';
    await load();
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  } finally {
    busy.value = false;
  }
}

async function createAsset() {
  if (!assetId.value.trim() || !assetSiteId.value || !assetPath.value.trim() || busy.value) return;
  busy.value = true;
  error.value = '';
  try {
    const payload: Record<string, unknown> = {
      data_asset_id: assetId.value.trim(),
      site_id: assetSiteId.value,
      path: assetPath.value.trim(),
      data_class: dataClass.value,
    };
    if (assetSha.value.trim()) payload.sha256 = assetSha.value.trim();
    await bioApi.createDataAsset(payload);
    showAsset.value = false;
    assetId.value = '';
    assetPath.value = '';
    assetSha.value = '';
    notice.value = 'DataAsset 元数据已登记（不上传 raw 数据）';
    await load();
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
    <div class="site-head">
      <div>
        <h1>Sites &amp; Data</h1>
        <p class="muted">Site/Data 元数据与 locality 约束。raw 数据不出 site；没有仪器电脑时只保留 pre-research。</p>
      </div>
      <div class="actions">
        <button class="btn" @click="showSite = !showSite">登记 Site</button>
        <button class="btn" @click="showAsset = !showAsset">登记 DataAsset</button>
      </div>
    </div>

    <p class="preresearch" role="status">
      <strong>B4 pre-research：</strong>仪器电脑和真实 FCS/仪器数据尚未接入。当前页面只登记元数据，不提供仪器数据上传入口，也不伪造设备能力。
    </p>

    <p v-if="loading" class="muted" aria-live="polite">加载 Sites &amp; Data…</p>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="notice" class="notice">{{ notice }}</p>

    <section v-if="showSite" class="bio-card form">
      <h2>登记 Site</h2>
      <label>Site ID<input v-model="siteId" placeholder="site_local" /></label>
      <label>Kind
        <select v-model="siteKind">
          <option value="workstation">workstation</option>
          <option value="server">server</option>
          <option value="hpc">hpc</option>
          <option value="edge_lab">edge_lab</option>
          <option value="instrument_pc">instrument_pc（pre-research）</option>
        </select>
      </label>
      <label>Runner kind<input v-model="runnerKind" placeholder="local" /></label>
      <label>Trust zone<input v-model="trustZone" placeholder="local" /></label>
      <button class="btn btn-primary" :disabled="busy || !siteId.trim()" @click="createSite">登记</button>
    </section>

    <section v-if="showAsset" class="bio-card form">
      <h2>登记 DataAsset 元数据</h2>
      <label>DataAsset ID<input v-model="assetId" placeholder="data_rnaseq_demo" /></label>
      <label>Site
        <select v-model="assetSiteId">
          <option v-for="site in sites" :key="site.site_id" :value="site.site_id">{{ site.site_id }}</option>
        </select>
      </label>
      <label>Local path<input v-model="assetPath" placeholder="D:\data\sample_A" /></label>
      <label>Data class
        <select v-model="dataClass">
          <option value="raw">raw</option>
          <option value="mixed">mixed</option>
          <option value="public">public</option>
        </select>
      </label>
      <label>SHA256（可选）<input v-model="assetSha" placeholder="sha256:..." /></label>
      <button class="btn btn-primary" :disabled="busy || !assetId.trim() || !assetSiteId || !assetPath.trim()" @click="createAsset">登记元数据</button>
    </section>

    <div class="site-grid">
      <section class="bio-card">
        <h2>Sites</h2>
        <p v-if="!sites.length" class="muted">还没有 Site。</p>
        <div v-for="site in sites" :key="site.site_id" class="site-row">
          <div>
            <strong>{{ site.site_id }}</strong>
            <span class="badge">{{ site.kind }}</span>
            <span class="badge">{{ site.status }}</span>
            <div class="muted">{{ site.runner_kind }} · trust_zone {{ site.trust_zone || 'local' }}</div>
            <div class="muted">data: {{ (site.allowed_data_classes || []).join(', ') || '—' }}</div>
          </div>
        </div>
      </section>

      <section class="bio-card">
        <h2>DataAssets</h2>
        <p v-if="!assets.length" class="muted">还没有 DataAsset。</p>
        <div v-else class="table-wrap">
        <table class="bio-table">
          <thead><tr><th>Asset</th><th>Site</th><th>Class</th><th>Assay</th></tr></thead>
          <tbody>
            <tr v-for="asset in assets" :key="asset.data_asset_id">
              <td><code>{{ asset.data_asset_id }}</code></td>
              <td>{{ asset.site_id }}</td>
              <td><span class="badge">{{ asset.data_class }}</span></td>
              <td>{{ asset.assay || '—' }}</td>
            </tr>
          </tbody>
        </table>
        </div>
        <p class="muted locality">Locality: raw/mixed 资产只能在所属 site 执行；跨 site 调度返回 <code>data_locality_denied</code>。</p>
      </section>
    </div>
  </section>
</template>

<style scoped>
.site-head { display: flex; justify-content: space-between; gap: 16px; align-items: flex-start; }
.actions { display: flex; gap: 8px; }
.preresearch { padding: 10px 12px; background: #fffbeb; border: 1px solid #fde68a; border-radius: 8px; font-size: 13px; }
.notice { padding: 8px 10px; background: #ecfdf5; border: 1px solid #a7f3d0; border-radius: 6px; color: #065f46; }
.bio-card { background: #fff; border: 1px solid var(--line); border-radius: 8px; padding: 14px; margin-bottom: 12px; min-width: 0; }
.bio-card h2 { margin: 0 0 10px; font-size: 15px; }
.site-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
.form { display: flex; flex-wrap: wrap; gap: 10px; align-items: end; }
.form h2 { width: 100%; margin: 0; }
label { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: var(--muted); }
input, select { border: 1px solid var(--line); border-radius: 6px; padding: 6px; font: inherit; }
.site-row { border-top: 1px solid var(--line); padding: 10px 0; }
.bio-table { width: 100%; border-collapse: collapse; font-size: 12px; }
.bio-table th, .bio-table td { text-align: left; padding: 5px 4px; border-bottom: 1px solid var(--line); }
.locality { margin-top: 10px; font-size: 12px; }
.btn-primary { background: var(--accent); color: #fff; border-color: var(--accent); }
@media (max-width: 800px) { .site-grid { grid-template-columns: 1fr; } }
</style>
