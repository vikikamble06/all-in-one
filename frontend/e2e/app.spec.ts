import { test, expect } from '@playwright/test';

test('homepage loads and navigates to compress tool', async ({ page }) => {
  await page.goto('http://localhost:5173');
  await expect(page.getByRole('heading', { name: /Everything You Need to Work With Documents/i })).toBeVisible();
  await page.getByRole('link', { name: /Compress PDF/i }).first().click();
  await expect(page.getByRole('heading', { name: /Compress PDF/i })).toBeVisible();
});

test('search filters tools accurately', async ({ page }) => {
  await page.goto('http://localhost:5173');
  await page.getByLabel('Search tools').fill('watermark');
  await expect(page.getByRole('link', { name: /Add Watermark/i })).toBeVisible();
});

