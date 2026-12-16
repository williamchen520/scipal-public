<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { papersApi } from '../api/papers';
import type { Paper } from '../api/types';
import PdfViewer from '../components/PdfViewer.vue';
import { useSessionStore } from '../stores/session';

const route = useRoute();
const session = useSessionStore();
const router = useRouter();
const paper = ref<Paper | null>(null);
const loading = ref(true);
const error = ref('');
const deleting = ref(false);
const paperId = String(route.params.id || '');
const canDelete = computed(() => {
  if (!paper.value) return false;
  const owner = paper.value.uploaded_by || '';
  return !owner || owner === session.user?.user_id;
});

async function load() {
  loading.value = true;
  error.value = '';
  try {
    paper.value = await papersApi.get(paperId);
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  } finally {
    loading.value = false;
  }
}

onMounted(load);
watch(() => session.user?.workspace_id, load);

async function remove() {
  if (!window.confirm('删除这篇文献及其缓存？此操作不可撤销。')) return;
  deleting.value = true;
  try {
    await papersApi.remove(paperId);
    await router.push('/papers');
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  } finally {
    deleting.value = false;
  }
}
</script>

<template>
  <section>
    <p v-if="loading" class="muted">加载中…</p>
    <p v-else-if="error" class="error">{{ error }}</p>
    <template v-else-if="paper">
      <div class="title-row">
        <h1>{{ paper.title || paper.paper_id }}</h1>
        <span v-if="paper.license" class="badge">{{ paper.license }}</span>
        <span v-if="paper.retracted" class="badge badge-danger">已撤稿</span>
        <button v-if="canDelete" class="btn btn-danger" :disabled="deleting" @click="remove">
          {{ deleting ? '删除中…' : '删除' }}
        </button>
        <button v-else class="btn" disabled title="仅上传者可删除">仅上传者可删除</button>
      </div>
      <p class="muted">
        {{ paper.journal || '—' }} · {{ paper.year || 'n.d.' }} · {{ paper.authors || '—' }}
      </p>
      <p class="muted">
        工作空间：{{ paper.workspace_id || session.user?.workspace_id || '—' }}
        <span v-if="paper.uploaded_by"> · 上传者：{{ paper.uploaded_by }}</span>
      </p>
      <p v-if="paper.retracted" class="error">该文献已被标记为撤稿，不应作为正式证据使用。</p>
      <section v-if="paper.audit?.length" class="audit">
        <h2>操作记录</h2>
        <ul>
          <li v-for="event in paper.audit" :key="event.event_id">
            {{ event.created_at }} · {{ event.action }} · {{ event.actor_id }} · {{ event.result }}
          </li>
        </ul>
      </section>
      <p><RouterLink class="btn" :to="`/qa?paper_id=${encodeURIComponent(paper.paper_id)}`">就这篇提问</RouterLink></p>
      <PdfViewer :src="papersApi.pdfUrl(paper.paper_id)" :license="paper.license" />
    </template>
  </section>
</template>

<style scoped>
.title-row { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; }
.title-row h1 { margin: 0; font-size: 22px; overflow-wrap: anywhere; }
.audit { margin-top: 14px; background: var(--panel); border: 1px solid var(--line); border-radius: 8px; padding: 10px 14px; }
.audit h2 { font-size: 15px; margin: 0 0 6px; }
.audit ul { margin: 0; padding-left: 18px; font-size: 13px; color: var(--muted); display: grid; gap: 4px; }
.audit li { overflow-wrap: anywhere; }
</style>
