<script setup lang="ts">
import { onMounted, ref } from 'vue';
import { useRoute, useRouter, RouterLink } from 'vue-router';
import { searchApi, type SearchPaper } from '../api/search';

const route = useRoute();
const router = useRouter();
const q = ref(typeof route.query.q === 'string' ? route.query.q : '');
const useOnline = ref(route.query.online === '1');
const results = ref<SearchPaper[] | null>(null);
const total = ref(0);
const loading = ref(false);
const error = ref('');

async function search() {
  const query = q.value.trim();
  if (!query || loading.value) return;
  loading.value = true;
  error.value = '';
  try {
    const result = await searchApi.hybrid(query, 20, useOnline.value);
    results.value = result.papers || [];
    total.value = result.total ?? 0;
    await router.replace({
      path: '/search',
      query: { q: query, ...(useOnline.value ? { online: '1' } : {}) },
    });
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
    results.value = [];
  } finally {
    loading.value = false;
  }
}

onMounted(() => {
  if (q.value) void search();
});
</script>

<template>
  <section>
    <h1>检索</h1>
    <form class="search-bar" @submit.prevent="search">
      <input v-model="q" placeholder="主题、基因、方法或 DOI" aria-label="检索词" />
      <label class="online"><input v-model="useOnline" type="checkbox" /> 含在线结果</label>
      <button class="btn" :disabled="loading || !q.trim()">{{ loading ? '检索中…' : '检索' }}</button>
    </form>
    <p class="muted hint">先查本地全文；勾选在线会额外查询 PubMed / PMC，速度更慢。</p>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-else-if="loading" class="muted" aria-live="polite">检索中…</p>
    <template v-else-if="results">
      <p class="muted">共 {{ total }} 条结果</p>
      <p v-if="results.length === 0" class="muted">没有匹配结果。</p>
      <ul v-else class="results">
        <li v-for="paper in results" :key="`${paper.source || 'local'}-${paper.paper_id}`" class="result">
          <RouterLink :to="`/papers/${paper.paper_id}`">
            {{ paper.title || paper.paper_id }}
          </RouterLink>
          <span v-if="paper.source" class="badge">{{ paper.source }}</span>
          <span v-if="paper.score !== undefined" class="badge score">{{ paper.score.toFixed(3) }}</span>
          <div class="muted meta">
            {{ paper.journal || '—' }} · {{ paper.year || 'n.d.' }} · {{ paper.authors || '—' }}
          </div>
          <p v-if="paper.abstract" class="abstract">{{ paper.abstract }}</p>
        </li>
      </ul>
    </template>
  </section>
</template>

<style scoped>
.search-bar { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; }
.search-bar input[type="text"], .search-bar > input { padding: 8px; border: 1px solid var(--line); border-radius: 6px; min-width: 320px; }
.online { font-size: 13px; color: var(--muted); display: flex; gap: 4px; align-items: center; }
.hint { font-size: 13px; }
.results { list-style: none; padding: 0; margin: 12px 0 0; display: grid; gap: 10px; }
.result { background: var(--panel); border: 1px solid var(--line); border-radius: 8px; padding: 12px 14px; box-shadow: var(--shadow); overflow-wrap: anywhere; }
.meta { margin-top: 6px; font-size: 13px; }
.abstract { margin: 8px 0 0; font-size: 13px; color: #374151; white-space: pre-wrap; overflow-wrap: anywhere; }
.score { background: #ecfdf5; color: #047857; }
</style>
