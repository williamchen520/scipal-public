import { expect, test } from '@playwright/test';

test('real backend serves session and papers', async ({ page }) => {
  const headers = { Authorization: 'Bearer e2e-token' };
  const me = await page.request.get('/api/auth/me', { headers });
  expect(me.status()).toBe(200);
  expect((await me.json()).user_id).toBe('local');

  const health = await page.request.get('/api/health', { headers });
  expect(health.status()).toBe(200);

  const papers = await page.request.get('/api/papers?limit=2', { headers });
  expect(papers.status()).toBe(200);
  const body = await papers.json();
  expect(Array.isArray(body.papers)).toBe(true);
  expect(typeof body.total).toBe('number');

  const search = await page.request.get(
    '/api/search/hybrid?q=diabetic%20panvascular%20disease&top_k=3',
    { headers, timeout: 180000 },
  );
  expect(search.status()).toBe(200);
  const searchBody = await search.json();
  expect(Array.isArray(searchBody.papers)).toBe(true);
  expect(searchBody.papers.length).toBeGreaterThan(0);
  expect(String(searchBody.papers[0].paper_id || '')).toContain('paper_');

  const ask = await page.request.post('/api/qa/ask_async', {
    headers,
    data: { question: 'What is SciPal?' },
    timeout: 30000,
  });
  expect(ask.status()).toBe(200);
  const taskId = (await ask.json()).task_id;
  expect(typeof taskId).toBe('string');

  let finalTask: any = null;
  for (let i = 0; i < 90; i += 1) {
    await page.waitForTimeout(2000);
    const status = await page.request.get(`/api/review/task/${taskId}`, { headers });
    expect(status.status()).toBe(200);
    finalTask = await status.json();
    if (['completed', 'failed', 'cancelled'].includes(finalTask.status)) break;
  }
  expect(['completed', 'failed', 'cancelled']).toContain(finalTask?.status);
  if (finalTask.status === 'completed') {
    expect(finalTask.result).toBeTruthy();
    expect(String(finalTask.result.answer || '').trim().length).toBeGreaterThan(0);
    expect(finalTask.result.error || '').toBe('');
  }

  await page.goto('/papers');
  await expect(page).toHaveURL(/\/papers$/);
  await expect(page.locator('h1')).toContainText('文献库');
  await expect(page.locator('.filters')).toBeVisible();
});


test('generates a real review', async ({ page }) => {
  test.setTimeout(900000);
  const headers = { Authorization: 'Bearer e2e-token' };
  const submitted = await page.request.post('/api/review/generate_async', {
    headers,
    data: {
      topic: 'diabetic panvascular disease',
      max_papers: 5,
      review_type: 'narrative',
      language: 'en',
      citation_style: 'apa',
      use_llm_verify: true,
    },
    timeout: 30000,
  });
  expect(submitted.status()).toBe(200);
  const taskId = (await submitted.json()).task_id;
  expect(typeof taskId).toBe('string');

  let finalTask: any = null;
  for (let i = 0; i < 150; i += 1) {
    await page.waitForTimeout(5000);
    const status = await page.request.get(`/api/review/task/${taskId}`, { headers });
    expect(status.status()).toBe(200);
    finalTask = await status.json();
    if (['completed', 'failed', 'cancelled'].includes(finalTask.status)) break;
  }
  expect(['completed', 'failed', 'cancelled']).toContain(finalTask?.status);
  if (finalTask.status === 'failed' || finalTask.status === 'cancelled') {
    throw new Error(`review ${finalTask.status}: ${finalTask.error || 'no error'}`);
  }
  expect(finalTask.result).toBeTruthy();
  expect(finalTask.result.use_llm_verify).toBe(true);
  expect(String(finalTask.result.corpus_snapshot || '')).toMatch(/^snap_/);
  expect(String(finalTask.result.markdown || '').trim().length).toBeGreaterThan(0);
  expect(Array.isArray(finalTask.result.references)).toBe(true);
  expect(finalTask.result.references.length).toBeGreaterThanOrEqual(3);
  expect(String(finalTask.result.markdown || '')).toMatch(/\[\d+\]/);

  // Citation support: every verified sentence must point at a real card,
  // and every card must map back to one of the returned references.
  const reviewId = finalTask.result.review_id;
  expect(typeof reviewId).toBe('string');
  const detail = await page.request.get(`/api/review/${reviewId}`, { headers });
  expect(detail.status()).toBe(200);
  const entry = await detail.json();
  expect(entry.corpus_snapshot).toBe(finalTask.result.corpus_snapshot);
  expect(Array.isArray(entry.sentences)).toBe(true);
  expect(entry.evidence_cards).toBeTruthy();
  expect(Object.keys(entry.evidence_cards).length).toBeGreaterThanOrEqual(6);
  for (const reference of entry.references || []) {
    expect(String(reference.title || '')).not.toMatch(/^paper_/);
  }

  const referencedPaperIds = new Set(
    (entry.references || []).map((ref: any) => String(ref.paper_id || '')).filter(Boolean),
  );
  expect(referencedPaperIds.size).toBeGreaterThan(0);
  const verified = entry.sentences.filter((sentence: any) => sentence.status === 'verified');
  expect(verified.length).toBeGreaterThan(0);
  expect(new Set(verified.map((sentence: any) => sentence.section_id)).size).toBeGreaterThanOrEqual(2);
  for (const sentence of verified) {
    expect(String(sentence.verification_note || '')).toContain('LLM');
  }

  const citedPaperIds = new Set<string>();
  for (const sentence of verified) {
    expect(Array.isArray(sentence.evidence_ids)).toBe(true);
    expect(sentence.evidence_ids.length).toBeGreaterThan(0);
    for (const evidenceId of sentence.evidence_ids) {
      const card = entry.evidence_cards[evidenceId];
      expect(card, `missing evidence card ${evidenceId}`).toBeTruthy();
      expect(String(card.content || '').trim().length).toBeGreaterThan(0);
      citedPaperIds.add(String(card.paper_id || ''));
      if (referencedPaperIds.size > 0) {
        expect(referencedPaperIds.has(String(card.paper_id || ''))).toBe(true);
      }
    }
  }
  for (const reference of entry.references || []) {
    expect(citedPaperIds.has(String(reference.paper_id || ''))).toBe(true);
  }
});
