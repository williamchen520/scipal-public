const { test, expect } = require('@playwright/test');

test('Vue viewer renders a PDF and shows the license banner', async ({ page }) => {
  const errors = [];
  page.on('pageerror', (error) => errors.push(String(error)));
  await page.goto('/viewer-vue.html?file=/sample.pdf&title=E2E');
  await expect(page.locator('.title')).toHaveText('E2E');
  await expect(page.locator('canvas')).toBeVisible();
  await expect(page.locator('.license')).toContainText('CC BY-NC');
  await expect(page.locator('.meta').first()).toContainText('1 / 1');
  expect(errors).toEqual([]);
});
