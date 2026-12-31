<script setup lang="ts">
withDefaults(defineProps<{
  open: boolean
  title: string
  summary: string
  objectLabel?: string
  objectId?: string
  why: string
  recorded?: string[]
  visibility: string
  cancelEffect: string
  confirmLabel?: string
  busy?: boolean
}>(), {
  objectLabel: '对象',
  objectId: '',
  recorded: () => [],
  confirmLabel: '确认',
  busy: false,
})

const emit = defineEmits<{
  confirm: []
  cancel: []
}>()
</script>

<template>
  <div v-if="open" class="dialog-backdrop" @click.self="emit('cancel')">
    <section
      class="dialog"
      role="dialog"
      aria-modal="true"
      :aria-label="title"
      tabindex="-1"
    >
      <header>
        <h2>{{ title }}</h2>
        <p class="muted">{{ summary }}</p>
      </header>

      <dl>
        <dt>{{ objectLabel }}</dt>
        <dd>{{ objectId || '—' }}</dd>
        <dt>为什么需要确认</dt>
        <dd>{{ why }}</dd>
        <dt>将记录</dt>
        <dd>
          <ul v-if="recorded.length" class="recorded">
            <li v-for="item in recorded" :key="item">{{ item }}</li>
          </ul>
          <span v-else class="muted">将按系统审计策略记录本次确认。</span>
        </dd>
        <dt>可见范围</dt>
        <dd>{{ visibility }}</dd>
        <dt>如果取消</dt>
        <dd>{{ cancelEffect }}</dd>
      </dl>

      <p class="trust-link">
        <RouterLink to="/trust" @click="emit('cancel')">了解记录与可见性说明</RouterLink>
      </p>

      <footer>
        <button class="btn" :disabled="busy" @click="emit('cancel')">取消</button>
        <button class="btn btn-primary" :disabled="busy" @click="emit('confirm')">
          {{ busy ? '处理中…' : confirmLabel }}
        </button>
      </footer>
    </section>
  </div>
</template>

<style scoped>
.dialog-backdrop {
  position: fixed;
  inset: 0;
  z-index: 100;
  display: grid;
  place-items: center;
  padding: 20px;
  background: rgba(16, 24, 40, .38);
}
.dialog {
  width: min(560px, 100%);
  max-height: min(720px, calc(100vh - 40px));
  overflow: auto;
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 10px;
  box-shadow: 0 18px 48px rgba(16, 24, 40, .22);
  padding: 18px;
}
h2 { margin: 0 0 6px; font-size: 18px; }
.muted { color: var(--muted); margin: 0; font-size: 13px; }
dl { display: grid; grid-template-columns: 110px minmax(0, 1fr); gap: 8px 12px; margin: 14px 0; font-size: 13px; }
dt { color: var(--muted); }
dd { margin: 0; overflow-wrap: anywhere; }
.recorded { margin: 0; padding-left: 18px; display: grid; gap: 3px; }
.trust-link { margin: 0; font-size: 12px; }
footer { display: flex; justify-content: flex-end; gap: 8px; margin-top: 16px; }
.btn-primary { background: var(--accent); color: #fff; border-color: var(--accent); }
@media (max-width: 560px) {
  dl { grid-template-columns: 1fr; gap: 2px; }
  dd { margin-bottom: 8px; }
}
</style>
