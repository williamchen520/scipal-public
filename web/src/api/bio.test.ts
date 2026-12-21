import { afterEach, describe, expect, it, vi } from 'vitest';
import { bioApi } from './bio';

afterEach(() => vi.unstubAllGlobals());

function mockJson(value: unknown) {
  return new Response(JSON.stringify(value), {
    status: 200,
    headers: { 'Content-Type': 'application/json' },
  });
}

describe('bio api', () => {
  it('loads case detail', async () => {
    const fetchMock = vi.fn().mockResolvedValue(mockJson({ case_id: 'case_1' }));
    vi.stubGlobal('fetch', fetchMock);
    const result = await bioApi.getCase('case_1');
    expect(result.case_id).toBe('case_1');
    expect(fetchMock.mock.calls[0][0]).toBe('/api/bio/cases/case_1');
  });

  it('creates a task graph version', async () => {
    const fetchMock = vi.fn().mockResolvedValue(mockJson({ task_graph_id: 'tg_1' }));
    vi.stubGlobal('fetch', fetchMock);
    await bioApi.createTaskGraph('case_1', { graph: { nodes: [], edges: [] } });
    expect(fetchMock.mock.calls[0][0]).toBe('/api/bio/cases/case_1/task-graphs');
    expect(fetchMock.mock.calls[0][1].method).toBe('POST');
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ graph: { nodes: [], edges: [] } });
  });

  it('signs off a report through the human action endpoint', async () => {
    const fetchMock = vi.fn().mockResolvedValue(mockJson({ report_id: 'r1', status: 'signed' }));
    vi.stubGlobal('fetch', fetchMock);
    const result = await bioApi.signoffReport('r1');
    expect(result.status).toBe('signed');
    expect(fetchMock.mock.calls[0][0]).toBe('/api/bio/reports/r1/signoff');
    expect(fetchMock.mock.calls[0][1].method).toBe('POST');
  });

  it('switches case mode', async () => {
    const fetchMock = vi.fn().mockResolvedValue(mockJson({ mode: 'regulated' }));
    vi.stubGlobal('fetch', fetchMock);
    await bioApi.setCaseMode('case_1', 'regulated', 'review');
    expect(fetchMock.mock.calls[0][0]).toBe('/api/bio/cases/case_1/mode');
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ mode: 'regulated', rationale: 'review' });
  });

  it('records a workbench review decision', async () => {
    const fetchMock = vi.fn().mockResolvedValue(mockJson({
      event_id: 'evt_1', persisted_to_audit_chain: true,
    }));
    vi.stubGlobal('fetch', fetchMock);
    const result = await bioApi.recordCodeReviewDecision({
      decision: { decision: 'approved', bundle_digest: 'sha256:demo' },
    });
    expect(result.event_id).toBe('evt_1');
    expect(fetchMock.mock.calls[0][0]).toBe('/api/code/review-decisions');
    expect(fetchMock.mock.calls[0][1].method).toBe('POST');
  });
});
