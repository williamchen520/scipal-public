const { test, expect } = require('@playwright/test');

const BASE = 'http://127.0.0.1:4173';
const XSS = '<img src=x onerror="window.__scipalXss=1">';

test.beforeEach(async ({ context }) => {
  await context.addCookies([
    {
      name: 'scipal_csrf',
      value: 'csrf-token-123',
      url: BASE,
    },
  ]);
});

test('legacy pages send CSRF and human-action headers without persisting the token', async ({ page }) => {
  const posts = [];
  await page.route('**/api/**', async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    if (request.method() === 'POST' && path === '/api/projects') {
      posts.push(request.headers());
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ project_id: 'proj_e2e' }),
      });
    }
    const bodies = {
      '/api/auth/me': {
        user_id: 'u_e2e',
        username: 'e2e',
        display_name: 'E2E',
        workspace_id: 'ws_e2e',
        workspaces: [{ workspace_id: 'ws_e2e', name: 'E2E', role: 'pi' }],
      },
      '/api/projects': { projects: [] },
      '/api/experiment-access-requests': { requests: [] },
    };
    return route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(bodies[path] || {}),
    });
  });

  await page.goto('/projects.html');
  await page.waitForSelector('#human-action');
  await page.fill('#human-action', 'human-secret');
  const humanHeader = await page.evaluate(async () => {
    await api('/api/projects', {
      method: 'POST',
      body: JSON.stringify({ name: 'x' }),
    });
    return true;
  });
  expect(humanHeader).toBe(true);
  expect(posts).toHaveLength(1);
  expect(posts[0]['x-csrf-token']).toBe('csrf-token-123');
  expect(posts[0]['x-scipal-human-action']).toBe('human-secret');
  await expect.poll(
    () => page.evaluate(() => sessionStorage.getItem('scipal-human-token')),
  ).toBeNull();

  await page.reload();
  await page.waitForSelector('#human-action');
  await expect(page.locator('#human-action')).toHaveValue('');
});

test('trace escapes untrusted metadata in the browser', async ({ page }) => {
  await page.route('**/api/papers/paper-1/trace?*', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        page: 1,
        bbox: [0, 0, 10, 10],
        section_path: [XSS],
        sentence: 'safe sentence',
        links: [
          {
            target_type: XSS,
            source: XSS,
            confidence: XSS,
            target_id: XSS,
            detail: { title: XSS },
          },
        ],
      }),
    });
  });
  await page.goto('/trace.html');
  await page.fill('#paper', 'paper-1');
  await page.fill('#sentence', 'sent-1');
  await page.click('button');
  await expect(page.locator('#links li')).toHaveCount(1);
  await page.waitForTimeout(100);
  expect(await page.locator('#links img').count()).toBe(0);
  expect(await page.evaluate(() => window.__scipalXss)).toBeUndefined();
  expect(await page.locator('#links').textContent()).toContain('<img');
});

test('compare escapes paper titles in option elements', async ({ page }) => {
  await page.route('**/api/papers', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        papers: [{ paper_id: 'paper-1', year: 2026, title: XSS }],
      }),
    });
  });
  await page.goto('/compare.html');
  await expect(page.locator('#leftSelect option')).toHaveCount(2);
  expect(await page.locator('#leftSelect img').count()).toBe(0);
  expect(await page.locator('#leftSelect').textContent()).toContain('<img');
  expect(await page.evaluate(() => window.__scipalXss)).toBeUndefined();
});

test('viewer escapes PDF error messages', async ({ page }) => {
  await page.route('**/vendor/pdf.min.mjs', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'text/javascript',
      body: [
        "export const GlobalWorkerOptions = {};",
        "export const getDocument = function(){ return { promise: Promise.reject(new Error(" +
          JSON.stringify(XSS) +
          ")) }; };",
      ].join("\n"),
    });
  });
  await page.goto('/viewer.html?file=/bad.pdf');
  await expect(page.locator('#viewer .loading')).toContainText('<img');
  expect(await page.locator('#viewer img').count()).toBe(0);
  expect(await page.evaluate(() => window.__scipalXss)).toBeUndefined();
});
