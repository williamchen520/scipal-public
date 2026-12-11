const { defineConfig } = require('@playwright/test');

module.exports = defineConfig({
  testDir: __dirname,
  timeout: 30000,
  use: { baseURL: 'http://127.0.0.1:4173', headless: true },
  webServer: {
    command: 'node server.js',
    url: 'http://127.0.0.1:4173/viewer-vue.html?file=/sample.pdf',
    reuseExistingServer: true,
    timeout: 30000,
  },
});
