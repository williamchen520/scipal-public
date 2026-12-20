const path = require('path');
const { test, expect } = require('@playwright/test');

test('package workbench renders graph plan compatibility and approval preview', async ({ page }) => {
  const errors = [];
  page.on('pageerror', (error) => errors.push(String(error)));
  await page.goto('/package-workbench.html');
  await page.setInputFiles(
    '#bundle-file',
    path.join(__dirname, 'package-workbench-fixture.json'),
  );
  await expect(page.locator('#package-summary')).toContainText('bio-demo');
  await expect(page.locator('#package-summary')).toContainText('bundle_digest=sha256:fixture');
  await expect(page.locator('#rule-summary')).toContainText('rules=passed');
  await expect(page.locator('#package-graph')).toContainText('test_run');
  await expect(page.locator('#refactor-plan')).toContainText('operation=split');
  await expect(page.locator('#compatibility')).toContainText('verdict=compatible');
  await expect(page.locator('#proposal-gate')).toContainText('promotion_ready=true');
  await expect(page.locator('#proposal-gate')).toContainText('attested=true');
  await expect(page.locator('#architecture-diagnostics')).toContainText('boundary_findings');
  await expect(page.locator('#architecture-diagnostics')).toContainText('COUP-1');
  await page.fill('#decision-reason', 'reviewed');
  await page.click('#approve');
  await expect(page.locator('#decision')).toContainText('"decision": "approved"');
  await expect(page.locator('#decision')).toContainText('"reason": "reviewed"');
  expect(errors).toEqual([]);
});

test('package workbench loads a same-origin bundle URL', async ({ page }) => {
  await page.route((url) => url.pathname === '/bundle.json', (route) => route.fulfill({
    path: path.join(__dirname, 'package-workbench-fixture.json'),
    contentType: 'application/json',
  }));
  await page.goto('/package-workbench.html?bundle=/bundle.json');
  await expect(page.locator('#package-summary')).toContainText('bio-demo');
  await expect(page.locator('#proposal-gate')).toContainText('promotion_ready=true');
});
