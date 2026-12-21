import { expect, test } from '@playwright/test';
import { readFileSync } from 'node:fs';
const pdf = readFileSync(new URL('./sample.pdf', import.meta.url));

test.beforeEach(async ({ page }) => {
  await page.route('**/api/auth/me', (route) => route.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify({
      user_id: 'u1', username: 'alice', workspace_id: 'ws1',
      workspaces: [{ workspace_id: 'ws1', name: 'Alpha' }, { workspace_id: 'ws2', name: 'Beta' }],
    }),
  }));
  await page.route('**/api/papers*', (route) => {
    const url = new URL(route.request().url());
    const q = (url.searchParams.get('q') || '').toLowerCase();
    const license = url.searchParams.get('license') || '';
    const retracted = url.searchParams.get('retracted') || '';
    const paper = { paper_id: 'p1', title: 'E2E paper', journal: 'J', year: 2026, authors: 'A', license: 'CC BY', retracted: true };
    const matched = (!q || paper.title.toLowerCase().includes(q) || paper.authors.toLowerCase().includes(q))
      && (!license || paper.license === license)
      && (retracted !== 'only' || paper.retracted)
      && (retracted !== 'exclude' || !paper.retracted);
    const papers = matched ? [paper] : [];
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ count: papers.length, total: papers.length, limit: 50, offset: 0, papers }),
    });
  });
  await page.route('**/api/papers/p1/pdf*', (route) => route.fulfill({
    status: 200,
    contentType: 'application/pdf',
    body: pdf,
    headers: { 'X-SciPal-License': 'CC BY' },
  }));
  await page.route('**/api/arbitration/tickets', (route) => route.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify({ tickets: [{ claim_id: 'c1', state: 'reviewing', age_hours: 3, overdue: false }] }),
  }));
  await page.route('**/api/arbitration/tickets/c1', (route) => route.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify({
      claim_id: 'c1',
      claim_text: 'Claim under review',
      status: 'disputed',
      ticket: { claim_id: 'c1', state: 'reviewing' },
      evidence: { supports: 1, opposes: 1, neutral: 0, total: 2, items: [{ paper_id: 'p1', relation: 'supports', quote: 'for' }] },
    }),
  }));
  await page.route('**/api/arbitration/tickets/c1/action', (route) => route.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify({ state: 'accepted_main', applied: true }),
  }));
  await page.route('**/api/review/generate_async', (route) => route.fulfill({
    status: 202,
    contentType: 'application/json',
    body: JSON.stringify({ task_id: 'r1' }),
  }));
  await page.route('**/api/review/task/r1', (route) => route.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify({
      task_id: 'r1',
      status: 'completed',
      result: { topic: 'CRISPR', review_id: 'rev1', markdown: 'Draft body text.', references: [{ paper_id: 'p1' }] },
    }),
  }));
  await page.route('**/api/qa/ask_async', (route) => route.fulfill({
    status: 202,
    contentType: 'application/json',
    body: JSON.stringify({ task_id: 't1' }),
  }));
  await page.route('**/api/review/task/t1', (route) => route.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify({
      task_id: 't1',
      status: 'completed',
      result: {
        answer: 'The paper reports a small effect.',
        citations: [{ paper_id: 'p1', title: 'E2E paper', quote: 'small effect' }],
      },
    }),
  }));
  await page.route('**/api/search/hybrid*', (route) => route.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify({
      query: 'crispr',
      total: 1,
      local_count: 1,
      online_count: 0,
      papers: [{ paper_id: 'p1', title: 'CRISPR paper', authors: 'A', journal: 'J', year: 2026, score: 0.87, source: 'local' }],
    }),
  }));
  await page.route('**/api/audit*', (route) => {
    const stats = route.request().url().includes('format=stats');
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(stats
        ? { total: 1, by_action: [{ action: 'delete', n: 1 }], by_actor: [{ actor_id: 'alice', n: 1 }], by_day: [{ day: '2026-12-11', n: 1 }] }
        : { count: 1, events: [{ event_id: 'e1', aggregate_id: 'p1', action: 'delete', actor_id: 'alice', result: 'success', created_at: '2026-12-11T00:00:00Z', before_json: { filename: 'p.pdf' }, after_json: {} }] }),
    });
  });
  await page.route('**/api/auth/workspace', (route) => route.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify({ workspace_id: 'ws2' }),
  }));
  await page.route('**/api/papers/p1', (route) => route.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify({ paper_id: 'p1', title: 'E2E paper', journal: 'J', year: 2026, authors: 'A', license: 'CC BY', retracted: true, uploaded_by: 'u1', workspace_id: 'ws1', audit: [{ event_id: 'e1', action: 'delete', actor_id: 'alice', result: 'success', created_at: '2026-12-11T00:00:00Z', before_json: { filename: 'p.pdf' }, after_json: {} }] }),
  }));
});

test('switch workspace updates active workspace', async ({ page }) => {
  await page.goto('/papers');
  const select = page.locator('select.workspace-select');
  await expect(select).toHaveValue('ws1');
  await select.selectOption('ws2');
  await expect(select).toHaveValue('ws2');
});

test('list -> detail -> PDF viewer', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  await page.goto('/papers');
  await expect(page.getByRole('link', { name: 'E2E paper' })).toBeVisible();
  await expect(page.getByText('已撤稿')).toBeVisible();
  await page.getByRole('link', { name: 'E2E paper' }).click();
  await expect(page.getByRole('heading', { name: 'E2E paper' })).toBeVisible();
  await expect(page.getByText('上传者：u1')).toBeVisible();
  await expect(page.getByText('操作记录')).toBeVisible();
  await expect(page.locator('.license')).toContainText('CC BY');
  await expect(page.locator('canvas')).toBeVisible();
  await expect(page.locator('.meta').first()).toContainText('1 / 1');
  expect(errors).toEqual([]);
});


test('redirects to login and returns after success', async ({ page }) => {
  await page.unroute('**/api/auth/me');
  let authed = false;
  await page.route('**/api/auth/me', (route) => authed
    ? route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ user_id: 'u1', username: 'alice', workspace_id: 'ws1' }),
      })
    : route.fulfill({ status: 401, contentType: 'application/json', body: '{}' }));
  await page.route('**/api/auth/login', (route) => {
    authed = true;
    return route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ user: { user_id: 'u1', username: 'alice' } }),
    });
  });

  await page.goto('/papers');
  await expect(page).toHaveURL(/\/login/);
  await page.getByLabel('用户名').fill('alice');
  await page.getByLabel('密码').fill('secret');
  await page.getByRole('button', { name: '登录' }).click();
  await expect(page).toHaveURL(/\/papers/);
  await expect(page.getByRole('link', { name: 'E2E paper' })).toBeVisible();
});


test('audit page filters and lists events', async ({ page }) => {
  await page.goto('/audit');
  await expect(page.locator('h1')).toBeVisible();
  await expect(page.locator('.stats')).toContainText('总数 1');
  await expect(page.locator('.trend')).toHaveAttribute('aria-label', /1 条/);
  await expect(page.locator('.audit-table')).toContainText('delete');
  await expect(page.locator('.audit-table')).toContainText('alice');
  await page.locator('.detail-row summary').click();
  await expect(page.locator('.detail-row pre')).toContainText('p.pdf');
  await page.locator('.filters input').nth(1).fill('delete');
  await page.locator('.filters button').click();
  await expect(page.locator('.stats')).toContainText('delete: 1');
});


test('filters the paper list', async ({ page }) => {
  await page.goto('/papers');
  const search = page.locator('.filters input');
  await search.fill('E2E');
  await expect(page.getByRole('link', { name: 'E2E paper' })).toBeVisible();
  await expect(page.locator('.count')).toHaveText('1 / 1');
  await search.fill('no-such-paper');
  await expect(page.locator('.paper-list')).toHaveCount(0);
  await expect(page.locator('.count')).toHaveText('0 / 0');
});


test('keeps paper filters in the URL', async ({ page }) => {
  await page.goto('/papers?q=E2E&sort=title');
  await expect(page.locator('.filters input')).toHaveValue('E2E');
  await expect(page.getByRole('link', { name: 'E2E paper' })).toBeVisible();
  await page.locator('.filters input').fill('no-such-paper');
  await expect.poll(() => page.url()).toContain('q=no-such-paper');
  await page.reload();
  await expect(page.locator('.filters input')).toHaveValue('no-such-paper');
  await expect(page.locator('.count')).toHaveText('0 / 0');
});


test('clears paper filters and the URL', async ({ page }) => {
  await page.goto('/papers?q=no-such-paper&sort=title');
  await expect(page.locator('.count')).toHaveText('0 / 0');
  await page.locator('.clear').click();
  await expect(page.locator('.filters input')).toHaveValue('');
  await expect(page.locator('.count')).toHaveText('1 / 1');
  await expect.poll(() => page.url()).not.toContain('q=');
});


test('filters by license and retraction', async ({ page }) => {
  await page.goto('/papers?retracted=only');
  await expect(page.locator('.count')).toHaveText('1 / 1');
  await page.goto('/papers?retracted=exclude');
  await expect(page.locator('.count')).toHaveText('0 / 0');
  await page.goto('/papers?license=CC%20BY');
  await expect(page.locator('.count')).toHaveText('1 / 1');
  await page.locator('.clear').click();
  await expect(page.locator('.count')).toHaveText('1 / 1');
  await expect.poll(() => page.url()).not.toContain('license=');
});


test('sends unauthenticated sessions to login', async ({ page }) => {
  await page.unroute('**/api/auth/me');
  await page.route('**/api/auth/me', (route) => route.fulfill({ status: 401, body: '{}' }));
  await page.goto('/papers');
  await expect(page).toHaveURL(/\/login\?next=/);
});

test('shows login failure detail', async ({ page }) => {
  await page.unroute('**/api/auth/me');
  await page.route('**/api/auth/me', (route) => route.fulfill({ status: 401, body: '{}' }));
  await page.route('**/api/auth/login', (route) => route.fulfill({
    status: 401,
    contentType: 'application/json',
    body: JSON.stringify({ error: 'invalid username or password' }),
  }));
  await page.goto('/login');
  await page.getByLabel('用户名').fill('alice');
  await page.getByLabel('密码').fill('wrong');
  await page.getByRole('button', { name: '登录' }).click();
  await expect(page.getByRole('alert')).toContainText('invalid username or password');
});

test('explains a blocked PDF', async ({ page }) => {
  await page.unroute('**/api/papers/p1/pdf*');
  await page.route('**/api/papers/p1/pdf*', (route) => route.fulfill({ status: 403, body: '{}' }));
  await page.goto('/papers/p1');
  await expect(page.getByText('没有权限读取该 PDF')).toBeVisible();
});
test('shows a not-found page', async ({ page }) => {
  await page.goto('/no-such-page');
  await expect(page.locator('h1')).toContainText('页面不存在');
  await expect(page.getByRole('link', { name: '返回文献库' })).toBeVisible();
});

test('rejects an external login redirect', async ({ page }) => {
  await page.unroute('**/api/auth/me');
  let authed = false;
  await page.route('**/api/auth/me', (route) => authed
    ? route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ user_id: 'u1', username: 'alice', workspace_id: 'ws1' }) })
    : route.fulfill({ status: 401, body: '{}' }));
  await page.route('**/api/auth/login', (route) => {
    authed = true;
    return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ user: { user_id: 'u1' } }) });
  });
  await page.goto('/login?next=//evil.example');
  await page.getByLabel('用户名').fill('alice');
  await page.getByLabel('密码').fill('secret');
  await page.getByRole('button', { name: '登录' }).click();
  await expect(page).toHaveURL(/\/papers$/);
});


test('searches papers from the URL', async ({ page }) => {
  await page.goto('/search?q=crispr');
  await expect(page.locator('.results')).toContainText('CRISPR paper');
  await expect(page.locator('.score')).toContainText('0.870');
  await page.getByRole('link', { name: 'CRISPR paper' }).click();
  await expect(page).toHaveURL(/\/papers\/p1/);
});


test('asks a question about a paper', async ({ page }) => {
  await page.goto('/qa?paper_id=p1');
  await page.getByLabel('问题').fill('What is the main finding?');
  await page.getByRole('button', { name: '提问' }).click();
  await expect(page.locator('.answer-text')).toContainText('small effect');
  await expect(page.getByRole('link', { name: 'E2E paper' })).toBeVisible();
});


test('generates a review draft', async ({ page }) => {
  await page.goto('/reviews');
  await page.locator('.review-form input').first().fill('CRISPR');
  await page.getByRole('button', { name: '生成综述' }).click();
  await expect(page.locator('.markdown')).toContainText('Draft body text');
  await expect(page.locator('.result-head')).toContainText('rev1');
});


test('applies a human arbitration action', async ({ page }) => {
  await page.goto('/hitl?claim=c1');
  await expect(page.locator('.claim')).toContainText('Claim under review');
  await page.locator('.reason textarea').fill('evidence is stronger');
  await page.getByRole('button', { name: '采纳主立场' }).click();
  await expect(page.locator('.ticket.active')).toContainText('c1');
});

test('loads the package workbench panel from a same-origin bundle URL', async ({ page }) => {
  const bundle = JSON.parse(readFileSync(
    new URL('../../frontend/e2e/package-workbench-fixture.json', import.meta.url),
    'utf8',
  ));
  await page.route('**/api/bio/code-workspaces', (route) => route.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify({ code_workspaces: [] }),
  }));
  await page.route('**/api/bio/tool-releases', (route) => route.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify({ tool_releases: [] }),
  }));
  await page.route((url) => url.pathname === '/bundle.json', (route) => route.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify(bundle),
  }));
  await page.route('**/api/code/review-decisions', (route) => route.fulfill({
    status: 201,
    contentType: 'application/json',
    body: JSON.stringify({
      event_id: 'evt_1', persisted_to_audit_chain: true,
    }),
  }));
  await page.goto('/bio/code');
  await page.getByPlaceholder('/path/to/bundle.json').fill('/bundle.json');
  await page.getByRole('button', { name: '加载 URL' }).click();
  await expect(page.locator('.summary')).toContainText('package=bio-demo');
  await expect(page.locator('.pills')).toContainText('rules=passed');
  await page.getByRole('button', { name: 'Approve preview' }).click();
  await page.getByRole('button', { name: 'Submit to audit' }).click();
  await expect(page.getByText('已写入审计链：evt_1')).toBeVisible();
});
