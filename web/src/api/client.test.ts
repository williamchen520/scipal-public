import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiError, api } from './client';

afterEach(() => vi.unstubAllGlobals());

describe('api client', () => {
  it('parses errors and request id', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(
      JSON.stringify({ error: 'paper not found', code: 'paper_not_found' }),
      { status: 404, headers: { 'Content-Type': 'application/json', 'X-Request-ID': 'req_1' } },
    )));
    await expect(api.get('/papers/x')).rejects.toMatchObject({
      status: 404,
      code: 'paper_not_found',
      requestId: 'req_1',
    });
  });

  it('dispatches unauthorized on 401', async () => {
    const listener = vi.fn();
    window.addEventListener('scipal:unauthorized', listener);
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('{}', { status: 401 })));
    await expect(api.get('/papers')).rejects.toBeInstanceOf(ApiError);
    expect(listener).toHaveBeenCalledOnce();
    window.removeEventListener('scipal:unauthorized', listener);
  });
});
