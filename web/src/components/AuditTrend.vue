<script setup lang="ts">
import { computed } from 'vue';

const props = defineProps<{ days: Array<{ day: string; n: number }> }>();
const max = computed(() => Math.max(1, ...props.days.map((item) => item.n)));
const label = computed(() => `审计趋势，共 ${props.days.reduce((sum, item) => sum + item.n, 0)} 条`);
</script>

<template>
  <div v-if="days.length" class="trend" role="img" :aria-label="label">
    <div
      v-for="item in days"
      :key="item.day"
      class="bar"
      :style="{ height: `${Math.max(4, (item.n / max) * 100)}%` }"
      :title="`${item.day}: ${item.n}`"
    ></div>
  </div>
</template>

<style scoped>
.trend { display: flex; align-items: flex-end; gap: 2px; height: 48px; padding: 4px 0; }
.bar { flex: 1; min-width: 4px; background: #93c5fd; border-radius: 2px 2px 0 0; }
.bar:hover { background: var(--accent); }
</style>
