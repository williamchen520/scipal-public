"""E8 tenant quota/lifecycle tests."""

from __future__ import annotations

import unittest
import json
from contextlib import redirect_stdout
from io import StringIO
from unittest import mock

from services.tenancy.capabilities import Principal
from services.tenancy.lifecycle import (
    LifecycleError,
    TenantLifecycleService,
    TenantQuota,
    quota_allows,
)
from scripts.project_quota import main as project_quota_main
from scripts.project_quota import parse_task_type_limits
from services.scheduler.project_quota import (
    PostgresProjectQuotaStore,
    ProjectAdmissionDecision,
    ProjectQuota,
    ProjectQuotaError,
    ProjectQuotaService,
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

    def test_persistent_quota_service_uses_store_counts_for_admission(self):
        class Store:
            def __init__(self):
                self.quota = ProjectQuota("p1", max_queued=2, max_running=1)
                self.admissions = []

            def get_quota(self, project_id):
                return self.quota if project_id == "p1" else None

            def set_quota(self, quota, *, actor=""):
                self.quota = quota
                return quota

            def counts(self, project_id):
                return {"queued": 2, "running": 0, "running_by_type": {}}

            def record_admission(self, decision, *, actor=""):
                self.admissions.append((decision, actor))

        store = Store()
        service = ProjectQuotaService(store)
        decision = service.admission("p1", task_type="paper_analysis", actor="u1")
        self.assertEqual(decision.action, "reject")
        self.assertEqual(decision.reason, "project_queue_quota_exceeded")
        self.assertEqual(store.admissions[-1][1], "u1")

    def test_quota_service_uses_transactional_store_when_available(self):
        class Store:
            def admission_in_transaction(self, pg, project_id, **kwargs):
                self.pg = pg
                self.kwargs = kwargs
                return ProjectAdmissionDecision(
                    project_id=project_id, action="admit", reason="ok", priority=5,
                )

        store = Store()
        service = ProjectQuotaService(store)
        with mock.patch("services.scheduler.project_quota.core_connection") as connection:
            pg = connection.return_value.__enter__.return_value
            decision = service.admission("p1", task_type="paper_analysis", actor="u1")
        self.assertEqual(decision.action, "admit")
        self.assertIs(store.pg, pg)
        self.assertEqual(store.kwargs["actor"], "u1")
        pg.commit.assert_called_once()

    def test_quota_service_snapshot_includes_defaults_and_usage(self):
        class Store:
            def get_quota(self, project_id):
                return None

            def counts(self, project_id):
                return {
                    "queued": 2,
                    "running": 1,
                    "running_by_type": {"paper_analysis": 1},
                }

        snapshot = ProjectQuotaService(Store()).snapshot("p1")
        self.assertTrue(snapshot["available"])
        self.assertFalse(snapshot["configured"])
        self.assertEqual(snapshot["quota"]["priority"], 5)
        self.assertEqual(snapshot["usage"]["queued"], 2)
        self.assertEqual(snapshot["usage"]["running_by_type"], {"paper_analysis": 1})

    def test_quota_cli_parses_task_type_limits(self):
        self.assertEqual(
            parse_task_type_limits(["paper_analysis=3", "code_rag=1"]),
            {"paper_analysis": 3, "code_rag": 1},
        )
        with self.assertRaises(ProjectQuotaError):
            parse_task_type_limits(["paper_analysis"])

    def test_store_preserves_zero_priority(self):
        quota = PostgresProjectQuotaStore._quota({
            "project_id": "p1",
            "max_queued": 1,
            "max_running": 2,
            "priority": 0,
            "task_type_limits": "{}",
            "updated_by": "ops",
        })
        self.assertEqual(quota.priority, 0)

    def test_quota_cli_set_preserves_unspecified_fields(self):
        class Store:
            def __init__(self):
                self.value = ProjectQuota(
                    "p1", max_queued=5, max_running=2, priority=7,
                    task_type_limits={"paper_analysis": 3},
                )
                self.saved = None

            def get_quota(self, project_id):
                return self.value if project_id == "p1" else None

            def set_quota(self, quota, *, actor=""):
                self.saved = quota
                return quota

        store = Store()
        with mock.patch("scripts.project_quota.PostgresProjectQuotaStore", return_value=store), \
             redirect_stdout(StringIO()):
            code = project_quota_main([
                "set", "--project", "p1", "--max-queued", "9", "--actor", "ops",
            ])
        self.assertEqual(code, 0)
        self.assertEqual(store.saved.max_queued, 9)
        self.assertEqual(store.saved.max_running, 2)
        self.assertEqual(store.saved.priority, 7)
        self.assertEqual(store.saved.task_type_limits, {"paper_analysis": 3})

    def test_quota_cli_list_outputs_json(self):
        class Store:
            def list_quotas(self):
                return [
                    ProjectQuota("p1", max_queued=1, max_running=2, priority=3),
                ]

        store = Store()
        output = StringIO()
        with mock.patch("scripts.project_quota.PostgresProjectQuotaStore", return_value=store), \
             redirect_stdout(output):
            code = project_quota_main(["list"])
        self.assertEqual(code, 0)
        values = json.loads(output.getvalue())
        self.assertEqual(values[0]["project_id"], "p1")
        self.assertEqual(values[0]["max_running"], 2)

    def test_quota_cli_delete_outputs_deleted(self):
        class Store:
            def delete_quota(self, project_id, *, actor=""):
                self.deleted = (project_id, actor)
                return True

        store = Store()
        output = StringIO()
        with mock.patch("scripts.project_quota.PostgresProjectQuotaStore", return_value=store), \
             redirect_stdout(output):
            code = project_quota_main(["delete", "--project", "p1", "--actor", "ops"])
        self.assertEqual(code, 0)
        self.assertEqual(store.deleted, ("p1", "ops"))
        self.assertEqual(json.loads(output.getvalue())["deleted"], True)


if __name__ == "__main__":
    unittest.main()
