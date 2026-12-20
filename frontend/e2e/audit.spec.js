const { test, expect } = require('@playwright/test');

test('audit report filters, paginates and exports approval rows', async ({ page }) => {
  const errors = [];
  page.on('pageerror', (error) => errors.push(String(error)));
  await page.goto('/audit.html');
  await expect(page.locator('#bio-audit-summary')).toContainText('chain_ok=true');
  await expect(page.locator('#bio-approvals table')).toBeVisible();
  await expect(page.locator('#bio-approvals tbody tr')).toHaveCount(5);
  await expect(page.locator('#bio-approvals-next')).toBeEnabled();

  await page.click('#bio-approvals-next');
  await expect(page.locator('#bio-approvals tbody tr')).toHaveCount(1);
  await expect(page.locator('#bio-approvals-next')).toBeDisabled();
  await page.click('#bio-approvals-prev');
  await expect(page.locator('#bio-approvals tbody tr')).toHaveCount(5);

  await page.selectOption('#bio-approvals-filter', 'expired');
  await expect(page.locator('#bio-approvals tbody tr')).toHaveCount(2);
  await page.selectOption('#bio-approvals-filter', 'active');
  await expect(page.locator('#bio-approvals tbody tr')).toHaveCount(3);

  await page.selectOption('#bio-runs-filter', 'running');
  await expect(page.locator('#bio-runs tbody tr')).toHaveCount(1);
  await page.selectOption('#bio-parameter-memory-filter', 'expired');
  await expect(page.locator('#bio-parameter-memory tbody tr')).toHaveCount(1);

  const [download] = await Promise.all([
    page.waitForEvent('download'),
    page.click('#bio-approvals-export'),
  ]);
  expect(download.suggestedFilename()).toBe('bio-approvals.csv');

  const [reportDownload] = await Promise.all([
    page.waitForEvent('download'),
    page.click('#bio-audit-export'),
  ]);
  expect(reportDownload.suggestedFilename()).toBe('audit-report.json');
  expect(errors).toEqual([]);
});
