<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue';
import * as pdfjsLib from 'pdfjs-dist';
import type { PDFDocumentProxy } from 'pdfjs-dist';
import workerUrl from 'pdfjs-dist/build/pdf.worker.min.mjs?url';

pdfjsLib.GlobalWorkerOptions.workerSrc = workerUrl;

const props = defineProps<{ src: string; license?: string }>();

const canvas = ref<HTMLCanvasElement | null>(null);
const pageNumber = ref(1);
const totalPages = ref(0);
const scale = ref(1.2);
const error = ref('');
const loading = ref(false);
let pdfDoc: PDFDocumentProxy | null = null;
let loadingTask: ReturnType<typeof pdfjsLib.getDocument> | null = null;

function describeError(e: unknown): string {
  return e instanceof Error ? e.message : String(e);
}

async function renderPage() {
  if (!pdfDoc || !canvas.value) return;
  try {
    const page = await pdfDoc.getPage(pageNumber.value);
    const viewport = page.getViewport({ scale: scale.value });
    const ctx = canvas.value.getContext('2d');
    if (!ctx) return;
    canvas.value.width = Math.floor(viewport.width);
    canvas.value.height = Math.floor(viewport.height);
    await page.render({ canvasContext: ctx, viewport, canvas: canvas.value } as never).promise;
  } catch (e) {
    error.value = describeError(e);
  }
}

async function load() {
  loading.value = true;
  error.value = '';
  try {
    if (loadingTask) await loadingTask.destroy();
    if (pdfDoc) await pdfDoc.destroy();
    const response = await fetch(props.src, { credentials: 'include' });
    if (response.status === 403) {
      throw new Error('没有权限读取该 PDF：可能受许可限制，或需要签名链接。');
    }
    if (!response.ok) {
      throw new Error(`PDF 读取失败：HTTP ${response.status}`);
    }
    const data = new Uint8Array(await response.arrayBuffer());
    loadingTask = pdfjsLib.getDocument({
      data,
      isEvalSupported: false,
      enableScripting: false,
    } as never);
    pdfDoc = await loadingTask.promise;
    totalPages.value = pdfDoc.numPages;
    pageNumber.value = 1;
    await renderPage();
  } catch (e) {
    error.value = describeError(e);
  } finally {
    loading.value = false;
  }
}

async function go(delta: number) {
  const next = pageNumber.value + delta;
  if (next < 1 || next > totalPages.value) return;
  pageNumber.value = next;
  await renderPage();
}

function zoom(delta: number) {
  scale.value = Math.min(3, Math.max(0.5, scale.value + delta));
  void renderPage();
}

watch(() => props.src, load);
onMounted(load);
onBeforeUnmount(() => {
  loadingTask?.destroy();
  pdfDoc?.destroy();
  loadingTask = null;
  pdfDoc = null;
});
</script>

<template>
  <div class="viewer">
    <div class="toolbar">
      <button class="btn" :disabled="pageNumber <= 1" @click="go(-1)">上一页</button>
      <span class="meta">{{ pageNumber }} / {{ totalPages || '-' }}</span>
      <button class="btn" :disabled="pageNumber >= totalPages" @click="go(1)">下一页</button>
      <button class="btn" @click="zoom(-0.2)">−</button>
      <span class="meta">{{ Math.round(scale * 100) }}%</span>
      <button class="btn" @click="zoom(0.2)">+</button>
    </div>
    <p v-if="license" class="license">许可：{{ license }}。仅限当前工作空间阅读。</p>
    <p v-if="error" class="error">{{ error }}</p>
    <button v-if="error" class="btn retry" @click="load">重试</button>
    <p v-else-if="loading" class="muted">PDF 加载中…</p>
    <div class="stage"><canvas ref="canvas" /></div>
  </div>
</template>

<style scoped>
.viewer { margin-top: 16px; border: 1px solid var(--line); border-radius: 8px; overflow: hidden; background: var(--panel); }
.toolbar { display: flex; gap: 8px; align-items: center; padding: 8px 10px; border-bottom: 1px solid var(--line); }
.meta { color: var(--muted); font-size: 13px; min-width: 64px; text-align: center; }
.license { margin: 0; padding: 8px 12px; background: #fff7ed; color: #9a3412; font-size: 13px; border-bottom: 1px solid #fed7aa; }
.retry { margin: 0 12px 8px; }
.stage { display: flex; justify-content: center; padding: 16px; overflow: auto; }
canvas { max-width: 100%; height: auto; box-shadow: 0 2px 12px rgba(0,0,0,.12); background: #fff; }
</style>
