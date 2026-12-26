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
from services.scheduler.project_quota import (
    ProjectQuota,
    ProjectQuotaError,
    ProjectQuotaRegistry,
    admit,
    order_queue,
    parse_priority,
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


class ProjectQuotaTest(unittest.TestCase):
    def test_priority_parsing_orders_high_first_then_arrival(self):
        self.assertEqual(parse_priority("high"), 0)
        self.assertEqual(parse_priority("low"), 9)
        self.assertEqual(parse_priority(3), 3)
        with self.assertRaises(ProjectQuotaError):
            parse_priority(99)
        ordered = order_queue([
            {"task_id": "low", "project_id": "p1", "priority": 9, "created_at": 1},
            {"task_id": "normal", "project_id": "p1", "priority": 5, "created_at": 1},
            {"task_id": "high", "project_id": "p1", "priority": 0, "created_at": 2},
        ])
        self.assertEqual([item["task_id"] for item in ordered], ["high", "normal", "low"])

    def test_project_queue_and_running_limits_produce_reject_or_queue(self):
        quota = ProjectQuota(
            "p1", max_queued=2, max_running=1,
            task_type_limits={"paper_analysis": 1},
        )
        rejected = admit(quota, queued=2, running=0, priority="high")
        self.assertEqual(rejected.action, "reject")
        self.assertEqual(rejected.reason, "project_queue_quota_exceeded")
        queued = admit(quota, queued=1, running=1)
        self.assertEqual(queued.action, "queue")
        self.assertEqual(queued.reason, "project_running_quota_exceeded")
        by_type = admit(
            quota, queued=0, running=0, task_type="paper_analysis",
            running_by_type={"paper_analysis": 1},
        )
        self.assertEqual(by_type.action, "queue")
        self.assertEqual(by_type.reason, "task_type_running_quota_exceeded")
        admitted = admit(quota, queued=0, running=0, task_type="paper_analysis")
        self.assertTrue(admitted.allowed)

    def test_registry_audits_quota_updates_and_admission_decisions(self):
        events = []
        registry = ProjectQuotaRegistry(events.append)
        quota = registry.set_quota(
            ProjectQuota("p1", max_queued=1, max_running=0, priority=3),
            actor="root",
        )
        self.assertEqual(quota.priority, 3)
        decision = registry.decide(
            "p1", queued=1, running=0, priority="low", task_id="t1", actor="u1",
        )
        self.assertEqual(decision.action, "reject")
        self.assertEqual(events[0]["action"], "project.quota.set")
        self.assertEqual(events[1]["action"], "project.admission")
        self.assertEqual(events[1]["actor"], "u1")

    def test_registry_orders_by_configured_project_priority(self):
        registry = ProjectQuotaRegistry()
        registry.set_quota(ProjectQuota("high-project", priority=0))
        registry.set_quota(ProjectQuota("low-project", priority=9))
        ordered = registry.order_queue([
            {"task_id": "low", "project_id": "low-project", "created_at": 1},
            {"task_id": "high", "project_id": "high-project", "created_at": 2},
        ])
        self.assertEqual([item["task_id"] for item in ordered], ["high", "low"])


if __name__ == "__main__":
    unittest.main()
