<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';
import { bioApi, type BioCase } from '../api/bio';

const router = useRouter();
const cases = ref<BioCase[]>([]);
const loading = ref(true);
const error = ref('');
const busy = ref(false);
const showCreate = ref(false);
const title = ref('');
const assay = ref('bulk_rna_seq');
const organism = ref('human');
const dataClass = ref('public');

const filtered = computed(() => cases.value);

async function load() {
  loading.value = true;
  error.value = '';
  try {
    cases.value = (await bioApi.listCases()).cases || [];
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  } finally {
    loading.value = false;
  }
}

async function create() {
  if (!title.value.trim() || busy.value) return;
  busy.value = true;
  error.value = '';
  try {
    const created = await bioApi.createCase({
      title: title.value.trim(),
      assay: assay.value,
      organism: organism.value,
      data_class: dataClass.value,
    });
    showCreate.value = false;
    title.value = '';
    await router.push(`/bio/cases/${encodeURIComponent(created.case_id)}`);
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
    <div class="bio-head">
      <div>
        <h1>Bio Cases</h1>
        <p class="muted">Case 驱动的研究工作台 · Research Mode · B4 仪器数据仍为预研</p>
      </div>
      <div class="bio-actions">
        <button class="btn" :disabled="loading" @click="load">刷新</button>
        <button class="btn btn-primary" @click="showCreate = !showCreate">新建 Case</button>
      </div>
    </div>

    <p v-if="error" class="error" role="alert">{{ error }}</p>

    <div v-if="showCreate" class="bio-panel create-panel">
      <h2>新建 BioCase</h2>
      <label>标题<input v-model="title" placeholder="例如 RNA-seq QC / sample A" /></label>
      <label>Assay
        <select v-model="assay">
          <option value="bulk_rna_seq">bulk RNA-seq</option>
          <option value="scrna_seq">scRNA-seq</option>
        </select>
      </label>
      <label>Organism
        <select v-model="organism">
          <option value="human">human</option>
          <option value="mouse">mouse</option>
        </select>
      </label>
      <label>数据分级
        <select v-model="dataClass">
          <option value="public">public</option>
          <option value="mixed">mixed</option>
          <option value="raw">raw</option>
        </select>
      </label>
      <button class="btn btn-primary" :disabled="busy || !title.trim()" @click="create">创建并打开</button>
      <p class="muted">第一版先用 synthetic/public 数据；raw 数据仍受 site locality 约束。</p>
    </div>

    <p v-if="loading" class="muted" aria-live="polite">加载中…</p>
    <p v-else-if="!filtered.length" class="empty">
      还没有 BioCase。创建一个合成 RNA-seq QC 示例开始。
    </p>
    <div v-else class="case-grid">
      <RouterLink v-for="item in filtered" :key="item.case_id" class="case-card" :to="`/bio/cases/${encodeURIComponent(item.case_id)}`">
        <div class="case-title">{{ item.title || item.case_id }}</div>
        <div class="case-meta">{{ item.assay || '未指定 assay' }} · {{ item.organism || '未指定 organism' }}</div>
        <div class="case-tags">
          <span class="badge">{{ item.data_class || 'raw' }}</span>
          <span class="badge">{{ item.status || 'draft' }}</span>
          <span class="badge">{{ item.mode || 'research' }}</span>
        </div>
        <div class="case-id">{{ item.case_id }}</div>
      </RouterLink>
    </div>
  </section>
</template>

<style scoped>
.bio-head { display: flex; justify-content: space-between; gap: 16px; align-items: flex-start; }
.bio-actions { display: flex; gap: 8px; }
.bio-panel { background: #fff; border: 1px solid var(--line); border-radius: 8px; padding: 14px; margin: 12px 0; }
.create-panel { display: flex; flex-wrap: wrap; gap: 10px; align-items: end; }
.create-panel h2 { width: 100%; margin: 0 0 4px; font-size: 16px; }
.create-panel label { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: var(--muted); }
.create-panel input, .create-panel select { border: 1px solid var(--line); border-radius: 6px; padding: 5px 7px; }
.btn-primary { background: var(--accent); color: #fff; border-color: var(--accent); }
.case-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 12px; }
.case-card { display: block; background: #fff; border: 1px solid var(--line); border-radius: 8px; padding: 14px; color: var(--text); }
.case-card:hover { border-color: var(--accent); }
.case-title { font-weight: 600; margin-bottom: 5px; }
.case-meta { color: var(--muted); font-size: 12px; }
.case-tags { display: flex; gap: 4px; margin: 10px 0; }
.case-tags .badge { margin-left: 0; }
.case-id { color: var(--muted); font-size: 11px; }
.empty { padding: 30px; background: #fff; border: 1px dashed var(--line); border-radius: 8px; color: var(--muted); }
</style>
