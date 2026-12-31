<script setup lang="ts">
import { onMounted, ref } from 'vue';
import { projectsApi, type Project } from '../api/projects';

const projects = ref<Project[]>([]);
const loading = ref(true);
const error = ref('');

async function load() {
  loading.value = true;
  error.value = '';
  try {
    const result = await projectsApi.list();
    projects.value = result.projects || [];
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  } finally {
    loading.value = false;
  }
}

function priorityText(project: Project): string {
  const snapshot = project.quota;
  if (!snapshot?.available || !snapshot.quota) return '—';
  const label = `优先级 ${snapshot.quota.priority}`;
  return snapshot.configured ? label : `${label}（默认）`;
}

function limitsText(project: Project): string {
  const limits = project.quota?.quota?.task_type_limits || {};
  const entries = Object.entries(limits);
  return entries.length ? entries.map(([key, value]) => `${key}=${value}`).join(', ') : '无额外限制';
}

onMounted(load);
</script>

<template>
  <section class="projects-page">
    <div class="page-head">
      <div>
        <h1>项目与配额</h1>
        <p class="muted">查看每个项目的运行/排队用量、优先级和任务类型限额。配额写入仍由运营 CLI 或 API 完成。</p>
      </div>
      <button class="btn" :disabled="loading" @click="load">刷新</button>
    </div>

    <p v-if="loading" class="muted" aria-live="polite">加载项目…</p>
    <p v-else-if="error" class="error" role="alert">{{ error }}</p>
    <p v-else-if="!projects.length" class="muted">当前工作区还没有项目。</p>
    <div v-else class="table-wrap">
      <table class="projects-table">
        <thead>
          <tr>
            <th>项目</th>
            <th>状态</th>
            <th>运行 / 排队</th>
            <th>优先级</th>
            <th>任务类型限额</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="project in projects" :key="project.project_id">
            <td>
              <strong>{{ project.name || project.project_id }}</strong>
              <div class="muted project-id">{{ project.project_id }}</div>
            </td>
            <td><span class="badge">{{ project.status || '—' }}</span></td>
            <td v-if="project.quota?.available">
              <div>运行 {{ project.quota.usage?.running ?? 0 }} / {{ project.quota.quota?.max_running || '∞' }}</div>
              <div class="muted">排队 {{ project.quota.usage?.queued ?? 0 }} / {{ project.quota.quota?.max_queued || '∞' }}</div>
            </td>
            <td v-else class="muted">quota 暂不可用</td>
            <td>{{ priorityText(project) }}</td>
            <td><code>{{ limitsText(project) }}</code></td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<style scoped>
.page-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; }
.page-head h1 { margin: 0 0 6px; }
.projects-table { width: 100%; border-collapse: collapse; font-size: 13px; }
.projects-table th, .projects-table td { text-align: left; padding: 9px 8px; border-bottom: 1px solid var(--line); vertical-align: top; }
.projects-table th { color: var(--muted); font-weight: 500; }
.project-id { font-size: 11px; overflow-wrap: anywhere; }
code { overflow-wrap: anywhere; }
</style>
