<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { RouterLink } from 'vue-router';
import { papersApi } from '../api/papers';
import { useSessionStore } from '../stores/session';
import type { Paper } from '../api/types';

const session = useSessionStore();
const papers = ref<Paper[]>([]);
const loading = ref(true);
const error = ref('');
const route = useRoute();
const router = useRouter();
const sortValues = ['year_desc', 'year_asc', 'title'] as const;
type SortValue = (typeof sortValues)[number];
const initialQuery = typeof route.query.q === 'string' ? route.query.q : '';
const initialSort = sortValues.includes(route.query.sort as SortValue)
  ? (route.query.sort as SortValue)
  : 'year_desc';
const query = ref(initialQuery);
const sort = ref<SortValue>(initialSort);
let syncingFromUrl = false;
let urlTimer: ReturnType<typeof setTimeout> | undefined;

function syncUrl() {
  if (syncingFromUrl) return;
  clearTimeout(urlTimer);
  urlTimer = setTimeout(() => {
    const next = { ...route.query };
    if (query.value.trim()) next.q = query.value.trim();
    else delete next.q;
    if (sort.value !== 'year_desc') next.sort = sort.value;
    else delete next.sort;
    void router.replace({ query: next });
  }, 150);
}

watch([query, sort], syncUrl);
watch(
  () => route.query,
  (next) => {
    syncingFromUrl = true;
    query.value = typeof next.q === 'string' ? next.q : '';
    sort.value = sortValues.includes(next.sort as SortValue) ? (next.sort as SortValue) : 'year_desc';
    void nextTick(() => {
      syncingFromUrl = false;
    });
  },
);

function clearFilters() {
  query.value = '';
  sort.value = 'year_desc';
}

const filtered = computed(() => {
  const q = query.value.trim().toLowerCase();
  const rows = papers.value.filter((paper) => {
    if (!q) return true;
    return [paper.title, paper.authors, paper.journal, paper.doi]
      .filter(Boolean)
      .some((value) => String(value).toLowerCase().includes(q));
  });
  return [...rows].sort((a, b) => {
    if (sort.value === 'title') return String(a.title || '').localeCompare(String(b.title || ''));
    const yearA = Number(a.year) || 0;
    const yearB = Number(b.year) || 0;
    return sort.value === 'year_asc' ? yearA - yearB : yearB - yearA;
  });
});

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
    <div class="filters">
      <label>搜索<input v-model="query" placeholder="标题 / 作者 / 期刊 / DOI" /></label>
      <label>排序
        <select v-model="sort">
          <option value="year_desc">年份降序</option>
          <option value="year_asc">年份升序</option>
          <option value="title">标题</option>
        </select>
      </label>
      <button v-if="query || sort !== 'year_desc'" class="btn clear" @click="clearFilters">清除筛选</button>
      <span class="muted count">{{ filtered.length }} / {{ papers.length }}</span>
    </div>
    <p v-if="loading" class="muted">加载中…</p>
    <p v-else-if="error" class="error">{{ error }}</p>
    <p v-else-if="papers.length === 0" class="muted">暂无文献。</p>
    <p v-else-if="filtered.length === 0" class="muted">没有匹配的文献。</p>
    <ul v-else class="paper-list">
      <li v-for="paper in filtered" :key="paper.paper_id" class="paper-row">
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
.filters { display: flex; gap: 10px; align-items: end; flex-wrap: wrap; margin-bottom: 14px; }
.filters label { display: grid; gap: 4px; font-size: 13px; }
.filters input, .filters select { padding: 6px 8px; border: 1px solid var(--line); border-radius: 6px; }
.filters input { width: 260px; }
.count { font-size: 13px; }
.paper-list { list-style: none; padding: 0; margin: 0; display: grid; gap: 10px; }
.paper-row { background: var(--panel); border: 1px solid var(--line); border-radius: 8px; padding: 12px 14px; }
.meta { margin-top: 6px; font-size: 13px; }
</style>
