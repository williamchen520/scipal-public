<script setup lang="ts">
import { onMounted, ref, watch } from 'vue';
import { RouterLink } from 'vue-router';
import { papersApi } from '../api/papers';
import { useSessionStore } from '../stores/session';
import type { Paper } from '../api/types';

const session = useSessionStore();
const papers = ref<Paper[]>([]);
const loading = ref(true);
const error = ref('');

async function load() {
  loading.value = true;
  error.value = '';
  try {
    papers.value = (await papersApi.list()).papers;
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  } finally {
    loading.value = false;
  }
}

onMounted(load);
watch(() => session.user?.workspace_id, load);
</script>

<template>
  <section>
    <h1>文献库</h1>
    <p v-if="loading" class="muted">加载中…</p>
    <p v-else-if="error" class="error">{{ error }}</p>
    <p v-else-if="papers.length === 0" class="muted">暂无文献。</p>
    <ul v-else class="paper-list">
      <li v-for="paper in papers" :key="paper.paper_id" class="paper-row">
        <RouterLink :to="`/papers/${paper.paper_id}`">
          {{ paper.title || paper.paper_id }}
        </RouterLink>
        <span v-if="paper.license" class="badge">{{ paper.license }}</span>
        <span v-if="paper.retracted" class="badge badge-danger">已撤稿</span>
        <div class="muted meta">
          {{ paper.journal || '—' }} · {{ paper.year || 'n.d.' }} · {{ paper.authors || '—' }}
        </div>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.paper-list { list-style: none; padding: 0; margin: 0; display: grid; gap: 10px; }
.paper-row { background: var(--panel); border: 1px solid var(--line); border-radius: 8px; padding: 12px 14px; }
.meta { margin-top: 6px; font-size: 13px; }
</style>
