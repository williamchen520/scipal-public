<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue';
import { useRoute, useRouter, RouterLink } from 'vue-router';
import { papersApi } from '../api/papers';
import { useSessionStore } from '../stores/session';
import type { Paper } from '../api/types';

const session = useSessionStore();
const route = useRoute();
const router = useRouter();
const sortValues = ['year_desc', 'year_asc', 'title'] as const;
type SortValue = (typeof sortValues)[number];
const retractedValues = ['all', 'only', 'exclude'] as const;
type RetractedValue = (typeof retractedValues)[number];

const initialQuery = typeof route.query.q === 'string' ? route.query.q : '';
const initialSort = sortValues.includes(route.query.sort as SortValue)
  ? (route.query.sort as SortValue)
  : 'year_desc';
const papers = ref<Paper[]>([]);
const total = ref(0);
const loading = ref(true);
const error = ref('');
const query = ref(initialQuery);
const sort = ref<SortValue>(initialSort);
const license = ref(typeof route.query.license === 'string' ? route.query.license : '');
const retracted = ref<RetractedValue>(
  retractedValues.includes(route.query.retracted as RetractedValue)
    ? (route.query.retracted as RetractedValue)
    : 'all',
);
const limit = 50;
const offset = ref(0);
let syncingFromUrl = false;
let urlTimer: ReturnType<typeof setTimeout> | undefined;
let loadTimer: ReturnType<typeof setTimeout> | undefined;

const licenses = computed(() =>
  [...new Set(papers.value.map((paper) => paper.license).filter(Boolean))].sort(),
);

const sorted = computed(() =>
  [...papers.value].sort((a, b) => {
    if (sort.value === 'title') return String(a.title || '').localeCompare(String(b.title || ''));
    const yearA = Number(a.year) || 0;
    const yearB = Number(b.year) || 0;
    return sort.value === 'year_asc' ? yearA - yearB : yearB - yearA;
  }),
);

async function load() {
  loading.value = true;
  error.value = '';
  try {
    const page = await papersApi.list({
      q: query.value.trim(),
      license: license.value,
      retracted: retracted.value === 'all' ? '' : retracted.value,
      limit,
      offset: offset.value,
    });
    papers.value = page.papers;
    total.value = page.total ?? page.count;
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  } finally {
    loading.value = false;
  }
}

function scheduleLoad() {
  clearTimeout(loadTimer);
  loadTimer = setTimeout(() => {
    void load();
  }, 250);
}

function clearFilters() {
  query.value = '';
  sort.value = 'year_desc';
  license.value = '';
  retracted.value = 'all';
}

function nextPage() {
  if (offset.value + limit >= total.value) return;
  offset.value += limit;
  void load();
}

function prevPage() {
  if (offset.value === 0) return;
  offset.value = Math.max(0, offset.value - limit);
  void load();
}

function syncUrl() {
  if (syncingFromUrl) return;
  clearTimeout(urlTimer);
  urlTimer = setTimeout(() => {
    const next = { ...route.query };
    if (query.value.trim()) next.q = query.value.trim();
    else delete next.q;
    if (sort.value !== 'year_desc') next.sort = sort.value;
    else delete next.sort;
    if (license.value) next.license = license.value;
    else delete next.license;
    if (retracted.value !== 'all') next.retracted = retracted.value;
    else delete next.retracted;
    void router.replace({ query: next });
  }, 150);
}

watch([query, license, retracted], () => {
  if (syncingFromUrl) return;
  offset.value = 0;
  scheduleLoad();
});
watch([query, sort, license, retracted], syncUrl);
watch(
  () => route.query,
  (next) => {
    syncingFromUrl = true;
    query.value = typeof next.q === 'string' ? next.q : '';
    sort.value = sortValues.includes(next.sort as SortValue) ? (next.sort as SortValue) : 'year_desc';
    license.value = typeof next.license === 'string' ? next.license : '';
    retracted.value = retractedValues.includes(next.retracted as RetractedValue)
      ? (next.retracted as RetractedValue)
      : 'all';
    offset.value = 0;
    void nextTick(() => {
      syncingFromUrl = false;
    });
    scheduleLoad();
  },
);
watch(
  () => session.user?.workspace_id,
  () => {
    offset.value = 0;
    void load();
  },
);

onMounted(load);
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
      <label>许可
        <select v-model="license">
          <option value="">全部</option>
          <option v-for="value in licenses" :key="value" :value="value">{{ value }}</option>
        </select>
      </label>
      <label>撤稿
        <select v-model="retracted">
          <option value="all">全部</option>
          <option value="only">仅撤稿</option>
          <option value="exclude">排除撤稿</option>
        </select>
      </label>
      <button v-if="query || sort !== 'year_desc' || license || retracted !== 'all'" class="btn clear" @click="clearFilters">清除筛选</button>
      <span class="muted count">{{ papers.length }} / {{ total }}</span>
    </div>
    <p v-if="loading" class="muted" aria-live="polite">加载中…</p>
    <p v-else-if="error" class="error" role="alert">{{ error }}</p>
    <p v-else-if="total === 0" class="muted">暂无文献。</p>
    <ul v-else class="paper-list">
      <li v-for="paper in sorted" :key="paper.paper_id" class="paper-row">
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
    <div class="pager">
      <button class="btn" :disabled="offset === 0 || loading" @click="prevPage">上一页</button>
      <button class="btn" :disabled="offset + limit >= total || loading" @click="nextPage">下一页</button>
    </div>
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
.pager { display: flex; gap: 8px; margin-top: 14px; }
</style>
