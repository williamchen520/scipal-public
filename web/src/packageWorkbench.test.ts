import { describe, expect, it } from 'vitest';
import { isSameOriginBundleUrl, makeDecision } from './packageWorkbench';

describe('package workbench helpers', () => {
  it('accepts only same-origin bundle URLs', () => {
    expect(isSameOriginBundleUrl('/bundle.json', 'http://127.0.0.1:5173/bio/code')).toBe(true);
    expect(isSameOriginBundleUrl('https://other.example/bundle.json', 'http://127.0.0.1:5173/bio/code')).toBe(false);
  });

  it('builds a local decision payload bound to the bundle digest', () => {
    const decision = makeDecision({
      profile: { package_name: 'bio-demo', version: '1.0.0', snapshot_id: 'snap_1', commit: 'abc' },
      bundle_digest: 'sha256:demo',
    }, 'approved', ' reviewed ');
    expect(decision).toMatchObject({
      decision: 'approved',
      reason: 'reviewed',
      package_name: 'bio-demo',
      version: '1.0.0',
      snapshot_id: 'snap_1',
      commit: 'abc',
      bundle_digest: 'sha256:demo',
      persisted_to_audit_chain: false,
    });
  });
});
