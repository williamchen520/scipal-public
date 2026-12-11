<script setup lang="ts">
import { useRouter } from 'vue-router';
import { useSessionStore } from './stores/session';

const session = useSessionStore();
const router = useRouter();

async function logout() {
  await session.logout();
  await router.push('/login');
}
</script>

<template>
  <header class="topbar">
    <RouterLink class="brand" to="/papers">SciPal</RouterLink>
    <span v-if="session.user" class="who">
      {{ session.user.display_name || session.user.username || session.user.user_id }}
      <span class="workspace">{{ session.user.workspace_id }}</span>
    </span>
    <button v-if="session.user" class="btn" @click="logout">退出</button>
  </header>
  <main class="page">
    <RouterView />
  </main>
</template>
