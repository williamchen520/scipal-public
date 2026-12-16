<script setup lang="ts">
import { onBeforeUnmount, ref } from 'vue';
import { reviewApi, type ReviewResult, type ReviewTask } from '../api/review';

const topic = ref('');
const maxPapers = ref(20);
const reviewType = ref('narrative');
const language = ref('en');
const taskId = ref('');
const status = ref('');
const progress = ref('');
const result = ref<ReviewResult | null>(null);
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
    const task: ReviewTask = await reviewApi.status(taskId.value);
    status.value = task.status || '';
    progress.value = task.progress_text || '';
    if (task.status === 'completed') {
      result.value = task.result || {};
      busy.value = false;
      return;
    }
    if (task.status === 'failed' || task.status === 'cancelled') {
      error.value = task.error || `任务${task.status}`;
      busy.value = false;
      return;
    }
    timer = setTimeout(poll, 2000);
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
    busy.value = false;
  }
}

async function generate() {
  const value = topic.value.trim();
  if (!value || busy.value) return;
  busy.value = true;
  error.value = '';
  result.value = null;
  status.value = 'queued';
  progress.value = '';
  stopPolling();
  try {
    const task = await reviewApi.generate({
      topic: value,
      max_papers: Number(maxPapers.value) || 20,
      review_type: reviewType.value,
      language: language.value,
    });
    taskId.value = task.task_id;
    timer = setTimeout(poll, 1000);
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
    busy.value = false;
  }
}

async function cancel() {
  if (!taskId.value) return;
  try {
    await reviewApi.cancel(taskId.value);
    stopPolling();
    busy.value = false;
    status.value = 'cancelled';
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  }
}

onBeforeUnmount(stopPolling);
</script>

<template>
  <section>
    <h1>综述</h1>
    <form class="review-form" @submit.prevent="generate">
      <label>主题
        <input v-model="topic" placeholder="例如：CRISPR off-target detection" :disabled="busy" required />
      </label>
      <div class="row">
        <label>论文数<input v-model.number="maxPapers" type="number" min="1" max="100" :disabled="busy" /></label>
        <label>类型
          <select v-model="reviewType" :disabled="busy">
            <option value="narrative">narrative</option>
            <option value="comparative">comparative</option>
            <option value="systematic">systematic</option>
          </select>
        </label>
        <label>语言
          <select v-model="language" :disabled="busy">
            <option value="en">English</option>
            <option value="zh">中文</option>
          </select>
        </label>
      </div>
      <div class="actions">
        <button class="btn" :disabled="busy || !topic.trim()">{{ busy ? '生成中…' : '生成综述' }}</button>
        <button v-if="busy" type="button" class="btn" @click="cancel">取消</button>
      </div>
    </form>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-else-if="busy" class="muted" aria-live="polite">
      {{ status }}<span v-if="progress"> · {{ progress }}</span>
    </p>
    <article v-if="result">
      <div class="result-head">
        <h2>{{ result.topic || topic }}</h2>
        <span v-if="result.review_id" class="badge">{{ result.review_id }}</span>
        <span v-if="result.references?.length" class="badge">{{ result.references.length }} refs</span>
      </div>
      <p v-if="result.warnings?.length" class="error">{{ result.warnings.join('；') }}</p>
      <pre class="markdown">{{ result.markdown || '（无正文）' }}</pre>
    </article>
  </section>
</template>

<style scoped>
.review-form { display: grid; gap: 12px; max-width: 860px; }
.review-form label { display: grid; gap: 4px; font-size: 13px; }
.review-form input, .review-form select { padding: 8px; border: 1px solid var(--line); border-radius: 6px; font: inherit; }
.row { display: flex; gap: 12px; flex-wrap: wrap; }
.row label { min-width: 120px; }
.actions { display: flex; gap: 8px; }
.result-head { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; margin-top: 18px; }
.result-head h2 { margin: 0; font-size: 20px; }
.markdown { margin-top: 12px; background: var(--panel); border: 1px solid var(--line); border-radius: 8px; padding: 16px; white-space: pre-wrap; overflow-wrap: anywhere; line-height: 1.6; font-family: inherit; }
</style>
