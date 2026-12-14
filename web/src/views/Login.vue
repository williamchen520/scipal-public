<script setup lang="ts">
import { ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { useSessionStore } from '../stores/session';

const session = useSessionStore();
const route = useRoute();
const router = useRouter();
const username = ref('');
const password = ref('');
const error = ref('');
const busy = ref(false);

async function submit() {
  if (busy.value) return;
  busy.value = true;
  error.value = '';
  try {
    await session.login(username.value, password.value);
    const requested = typeof route.query.next === 'string' ? route.query.next : '/papers';
    const next = requested.startsWith('/') && !requested.startsWith('//') ? requested : '/papers';
    await router.push(next);
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <section class="login">
    <h1>登录 SciPal</h1>
    <form @submit.prevent="submit">
      <label>用户名<input v-model="username" autocomplete="username" :disabled="busy" required autofocus /></label>
      <label>密码<input v-model="password" type="password" autocomplete="current-password" :disabled="busy" required /></label>
      <button class="btn" :disabled="busy">{{ busy ? '登录中…' : '登录' }}</button>
      <p v-if="error" class="error" role="alert">{{ error }}</p>
    </form>
  </section>
</template>

<style scoped>
.login { max-width: 360px; margin: 8vh auto; background: var(--panel); border: 1px solid var(--line); border-radius: 10px; padding: 24px; }
form { display: grid; gap: 12px; }
label { display: grid; gap: 4px; font-size: 13px; }
input { padding: 8px; border: 1px solid var(--line); border-radius: 6px; }
</style>
