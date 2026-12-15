"""E8 tenant quota/lifecycle tests."""

from __future__ import annotations

import unittest

from services.tenancy.capabilities import Principal
from services.tenancy.lifecycle import (
    LifecycleError,
    TenantLifecycleService,
    TenantQuota,
    quota_allows,
)


class FakeStore:
    def __init__(self):
        self.quotas = {}
        self.plans = []
        self.disabled = []

    def set_quota(self, quota, *, actor):
        self.quotas[quota.tenant_id] = quota
        return quota

    def get_quota(self, tenant_id):
        return self.quotas.get(tenant_id)

    def create_plan(self, plan, *, actor):
        self.plans.append(plan)
        return plan

    def disable_stack(self, tenant_id, *, actor, reason):
        self.disabled.append((tenant_id, actor, reason))
        return {"tenant_id": tenant_id, "status": "disabled"}


def platform():
    return Principal(user_id="root", platform_role="platform_owner")


class TenantLifecycleTest(unittest.TestCase):
    def test_quota_requires_platform_and_non_negative(self):
        svc = TenantLifecycleService(FakeStore())
        with self.assertRaises(Exception):
            svc.set_quota(Principal(user_id="u"), "acme", max_artifacts=10)
        with self.assertRaises(LifecycleError):
            svc.set_quota(platform(), "acme", max_artifacts=-1)
        quota = svc.set_quota(platform(), "acme", max_artifacts=10, max_artifact_bytes=1024)
        self.assertEqual(svc.get_quota(platform(), "acme"), quota)

    def test_lifecycle_plans(self):
        svc = TenantLifecycleService(FakeStore())
        delete = svc.plan(platform(), "acme", "delete", reason="contract ended")
        self.assertEqual(delete["action"], "delete")
        migrate = svc.plan(platform(), "acme", "migrate", target="scipal_tenant_acme_v2")
        self.assertEqual(migrate["target"], "scipal_tenant_acme_v2")
        with self.assertRaises(LifecycleError):
            svc.plan(platform(), "acme", "migrate")
        with self.assertRaises(LifecycleError):
            svc.plan(platform(), "acme", "drop")

    def test_disable_does_not_drop(self):
        store = FakeStore()
        svc = TenantLifecycleService(store)
        result = svc.disable(platform(), "acme", reason="offboarding")
        self.assertEqual(result["status"], "disabled")
        self.assertEqual(store.disabled[0][0], "acme")

    def test_quota_allows(self):
        quota = TenantQuota("acme", max_artifact_bytes=10, max_artifacts=2, max_concurrent_runs=1)
        self.assertTrue(quota_allows(quota, artifacts=2, bytes_used=10, concurrent_runs=1))
        self.assertFalse(quota_allows(quota, artifacts=3, bytes_used=10, concurrent_runs=1))
        self.assertFalse(quota_allows(quota, artifacts=1, bytes_used=11, concurrent_runs=1))

    def test_migration_declares_lifecycle_tables(self):
        from pathlib import Path
        text = Path("deploy/sql/113_tenant_lifecycle.sql").read_text(encoding="utf-8")
        for field in ("tenant_quotas", "tenant_lifecycle_plans", "max_artifacts", "migrate"):
            self.assertIn(field, text)


if __name__ == "__main__":
    unittest.main()
