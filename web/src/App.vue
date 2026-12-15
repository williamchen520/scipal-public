<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { useSessionStore } from './stores/session';

const session = useSessionStore();
const router = useRouter();
const route = useRoute();
const switching = ref(false);
const workspaceError = ref('');

function onUnauthorized() {
  if (route.path === '/login') return;
  session.expire();
  void router.replace({ path: '/login', query: { next: route.fullPath } });
}

async function switchWorkspace(workspaceId: string) {
  switching.value = true;
  workspaceError.value = '';
  try {
    await session.switchWorkspace(workspaceId);
  } catch (e) {
    workspaceError.value = e instanceof Error ? e.message : String(e);
  } finally {
    switching.value = false;
  }
}

async function logout() {
  await session.logout();
  await router.push('/login');
}

onMounted(() => window.addEventListener('scipal:unauthorized', onUnauthorized));
onBeforeUnmount(() => window.removeEventListener('scipal:unauthorized', onUnauthorized));
</script>

<template>
  <header class="topbar">
    <RouterLink class="brand" to="/papers">SciPal</RouterLink>
    <RouterLink v-if="session.user" class="nav" to="/papers">文献</RouterLink>
    <RouterLink v-if="session.user" class="nav" to="/bio/cases">Bio</RouterLink>
    <RouterLink v-if="session.user" class="nav" to="/bio/code">Code</RouterLink>
    <RouterLink v-if="session.user" class="nav" to="/bio/sites">Sites</RouterLink>
    <RouterLink v-if="session.user" class="nav" to="/bio/platform">平台</RouterLink>
    <RouterLink v-if="session.user" class="nav" to="/search">检索</RouterLink>
    <RouterLink v-if="session.user" class="nav" to="/qa">问答</RouterLink>
    <RouterLink v-if="session.user" class="nav" to="/reviews">综述</RouterLink>
    <RouterLink v-if="session.user" class="nav" to="/hitl">仲裁</RouterLink>
    <RouterLink v-if="session.user" class="nav" to="/audit">审计</RouterLink>
    <span v-if="session.user" class="who">
      {{ session.user.display_name || session.user.username || session.user.user_id }}
      <select
        v-if="session.workspaces.length > 1"
        class="workspace-select"
        :value="session.user.workspace_id"
        :disabled="switching"
        @change="switchWorkspace(($event.target as HTMLSelectElement).value)"
      >
        <option v-for="ws in session.workspaces" :key="ws.workspace_id" :value="ws.workspace_id">
          {{ ws.name || ws.workspace_id }}
        </option>
      </select>
      <span v-else class="workspace">{{ session.user.workspace_id }}</span>
    </span>
    <button v-if="session.user" class="btn" @click="logout">退出</button>
  </header>
  <p v-if="workspaceError" class="error workspace-error" role="alert">{{ workspaceError }}</p>
  <main class="page">
    <RouterView />
  </main>
</template>
