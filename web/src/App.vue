<script setup lang="ts">
import { useRouter } from 'vue-router';
import { useSessionStore } from './stores/session';

const session = useSessionStore();
const router = useRouter();

async function switchWorkspace(workspaceId: string) {
  await session.switchWorkspace(workspaceId);
}

async function logout() {
  await session.logout();
  await router.push('/login');
}
</script>

<template>
  <header class="topbar">
    <RouterLink class="brand" to="/papers">SciPal</RouterLink>
    <RouterLink v-if="session.user" class="nav" to="/papers">文献</RouterLink>
    <RouterLink v-if="session.user" class="nav" to="/audit">审计</RouterLink>
    <span v-if="session.user" class="who">
      {{ session.user.display_name || session.user.username || session.user.user_id }}
      <select
        v-if="session.workspaces.length > 1"
        class="workspace-select"
        :value="session.user.workspace_id"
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
  <main class="page">
    <RouterView />
  </main>
</template>
