import { afterEach, describe, expect, it, vi } from 'vitest';
import { projectsApi } from './projects';

afterEach(() => vi.unstubAllGlobals());

function mockJson(value: unknown) {
  return new Response(JSON.stringify(value), {
    status: 200,
    headers: { 'Content-Type': 'application/json' },
  });
}

describe('projects api', () => {
  it('requests project quota snapshots with the project list', async () => {
    const fetchMock = vi.fn().mockResolvedValue(mockJson({ projects: [] }));
    vi.stubGlobal('fetch', fetchMock);
    await projectsApi.list();
    expect(fetchMock.mock.calls[0][0]).toBe('/api/projects?include_quota=1');
  });

  it('requests a project detail with quota', async () => {
    const fetchMock = vi.fn().mockResolvedValue(mockJson({ project_id: 'p1', name: 'P' }));
    vi.stubGlobal('fetch', fetchMock);
    const result = await projectsApi.get('p1');
    expect(result.project_id).toBe('p1');
    expect(fetchMock.mock.calls[0][0]).toBe('/api/projects/p1?include_quota=1');
  });
});
