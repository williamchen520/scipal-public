<script setup lang="ts">
import { onBeforeUnmount, ref } from 'vue';
import { useRoute, RouterLink } from 'vue-router';
import { qaApi, type QaCitation, type TaskStatus } from '../api/qa';

const route = useRoute();
const question = ref('');
const paperId = ref(typeof route.query.paper_id === 'string' ? route.query.paper_id : '');
const taskId = ref('');
const status = ref('');
const progress = ref('');
const answer = ref('');
const citations = ref<QaCitation[]>([]);
const error = ref('');
const busy = ref(false);
let timer: ReturnType<typeof setTimeout> | undefined;

function stopPolling() {
  if (timer) clearTimeout(timer);
  timer = undefined;
}

async function poll() {
  if (!taskId.value) return;
  try {
    const task: TaskStatus = await qaApi.status(taskId.value);
    status.value = task.status || '';
    progress.value = task.progress_text || '';
    if (task.status === 'completed') {
      const result = task.result || {};
      answer.value = result.answer || '';
      citations.value = result.citations || [];
      busy.value = false;
      return;
    }
    if (task.status === 'failed' || task.status === 'cancelled') {
      error.value = task.error || `任务${task.status}`;
      busy.value = false;
      return;
    }
    timer = setTimeout(poll, 1500);
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
    busy.value = false;
  }
}

async function ask() {
  const q = question.value.trim();
  if (!q || busy.value) return;
  busy.value = true;
  error.value = '';
  answer.value = '';
  citations.value = [];
  status.value = 'queued';
  progress.value = '';
  stopPolling();
  try {
    const task = await qaApi.ask(q, paperId.value.trim());
    taskId.value = task.task_id;
    timer = setTimeout(poll, 500);
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
    busy.value = false;
  }
}

onBeforeUnmount(stopPolling);
</script>

<template>
  <section>
    <h1>问答</h1>
    <form class="qa-form" @submit.prevent="ask">
      <label>问题
        <textarea v-model="question" rows="3" placeholder="例如：这篇论文的主要结论是什么？" :disabled="busy" required></textarea>
      </label>
      <label>限定论文 ID（可选）
        <input v-model="paperId" placeholder="paper_id" :disabled="busy" />
      </label>
      <button class="btn" :disabled="busy || !question.trim()">{{ busy ? '生成中…' : '提问' }}</button>
    </form>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-else-if="busy" class="muted" aria-live="polite">
      {{ status }}<span v-if="progress"> · {{ progress }}</span>
    </p>
    <article v-if="answer" class="answer">
      <h2>回答</h2>
      <p class="answer-text">{{ answer }}</p>
      <div v-if="citations.length" class="citations">
        <h3>引用</h3>
        <ul>
          <li v-for="(citation, index) in citations" :key="citation.sentence_id || index">
            <RouterLink v-if="citation.paper_id" :to="`/papers/${citation.paper_id}`">
              {{ citation.title || citation.paper_id }}
            </RouterLink>
            <span v-else>{{ citation.title || '未标注来源' }}</span>
            <blockquote v-if="citation.quote">{{ citation.quote }}</blockquote>
          </li>
        </ul>
      </div>
    </article>
  </section>
</template>

<style scoped>
.qa-form { display: grid; gap: 12px; max-width: 760px; }
.qa-form label { display: grid; gap: 4px; font-size: 13px; }
textarea, .qa-form input { padding: 8px; border: 1px solid var(--line); border-radius: 6px; font: inherit; }
.answer { margin-top: 18px; background: var(--panel); border: 1px solid var(--line); border-radius: 8px; padding: 14px 16px; overflow-wrap: anywhere; }
.answer h2 { margin: 0 0 8px; font-size: 18px; }
.answer-text { white-space: pre-wrap; line-height: 1.6; overflow-wrap: anywhere; }
.citations { margin-top: 14px; border-top: 1px solid var(--line); padding-top: 10px; }
.citations h3 { font-size: 14px; margin: 0 0 6px; }
.citations ul { margin: 0; padding-left: 18px; font-size: 13px; }
.citations li { margin-bottom: 8px; }
.citations a { font-weight: 600; }
blockquote { margin: 4px 0 8px; color: var(--muted); border-left: 3px solid var(--line); padding-left: 8px; }
</style>
