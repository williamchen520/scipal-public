const { test, expect } = require('@playwright/test');

test('code workbench renders libraries and the file tree', async ({ page }) => {
  const errors = [];
  page.on('pageerror', (error) => errors.push(String(error)));
  await page.goto('/code.html');
  await expect(page.locator('#library option')).toHaveCount(1);
  await expect(page.locator('#tree')).toContainText('mod.py');
  await expect(page.locator('#error')).toHaveText('');
  expect(errors).toEqual([]);
});
