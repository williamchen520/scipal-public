export type Bundle = Record<string, any>;

export function isSameOriginBundleUrl(value: string, base: string): boolean {
  const target = new URL(value, base);
  return target.origin === new URL(base).origin;
}

export function makeDecision(
  bundle: Bundle,
  decision: 'approved' | 'rejected',
  reason: string,
): Record<string, any> {
  const profile = bundle.profile || {};
  return {
    decision,
    reason: reason.trim(),
    package_name: profile.package_name || '',
    version: profile.version || '',
    snapshot_id: profile.snapshot_id || '',
    commit: profile.commit || '',
    bundle_digest: bundle.bundle_digest || '',
    decided_at: new Date().toISOString(),
    persisted_to_audit_chain: false,
  };
}
