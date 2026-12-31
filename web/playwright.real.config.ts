import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './e2e-real',
  timeout: 900000,
  use: {
    baseURL: 'http://127.0.0.1:4176',
    headless: true,
    extraHTTPHeaders: { Authorization: 'Bearer e2e-token' },
  },
  webServer: {
    command: `${process.env.SCIPAL_PYTHON || 'python'} ../scripts/web_e2e_server.py`,
    url: 'http://127.0.0.1:4176/',
    reuseExistingServer: false,
    timeout: 120000,
    env: {
      SCIPAL_API_TOKEN: 'e2e-token',
      PYTHONUTF8: '1',
      SCIPAL_DEFAULT_USER_ID: 'local',
      SCIPAL_DEFAULT_WORKSPACE_ID: 'ws_default',
      SCIPAL_PG_CORPUS_DSN: process.env.SCIPAL_PG_CORPUS_DSN || process.env.SCIPAL_PG_OWNER_DSN || '',
      SCIPAL_VECTOR_BACKEND: 'pgvector',
      SCIPAL_SEARCH_META_BACKEND: 'postgres',
      SCIPAL_REVIEW_VERIFY_ALL: '1',
    },
  },
});
