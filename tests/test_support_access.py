"""E6 support access: break-glass, dual approval, expiry, audit events."""

from __future__ import annotations

import unittest
from dataclasses import replace
from datetime import datetime, timedelta, timezone

from services.tenancy.capabilities import Principal
from services.tenancy.support_access import (
    SupportAccessError,
    SupportAccessService,
)

T0 = datetime(2026, 12, 15, tzinfo=timezone.utc)


class FakeStore:
    def __init__(self):
        self.grants = {}
        self.approval_rows = {}
        self.events = []

    def create(self, grant, *, actor_id, now):
        self.grants[grant.grant_id] = grant
        self.events.append(("requested", grant.grant_id, actor_id, grant.status))
        return grant

    def get(self, grant_id):
        return self.grants.get(grant_id)

    def approvals(self, grant_id):
        return list(self.approval_rows.get(grant_id, {}).values())

    def add_approval(self, grant_id, approver_id, decision, reason, *, now):
        self.approval_rows.setdefault(grant_id, {})[approver_id] = {
            "approver_id": approver_id, "decision": decision, "reason": reason,
        }

    def set_status(self, grant, status, *, actor_id, now):
        saved = replace(grant, status=status)
        self.grants[grant.grant_id] = saved
        self.events.append((status, grant.grant_id, actor_id, status))
        return saved


def platform(user_id="root"):
    return Principal(user_id=user_id, platform_role="platform_owner")


class SupportAccessTest(unittest.TestCase):
    def test_request_requires_platform_and_reason(self):
        svc = SupportAccessService(FakeStore())
        with self.assertRaises(Exception):
            svc.request(Principal(user_id="u"), "acme", "why", now=T0)
        with self.assertRaises(SupportAccessError):
            svc.request(platform(), "acme", "", now=T0)
        with self.assertRaises(SupportAccessError):
            svc.request(platform(), "acme", "why", ttl_minutes=61, now=T0)

    def test_two_distinct_approvals_activate(self):
        store = FakeStore()
        svc = SupportAccessService(store)
        grant = svc.request(platform(), "acme", "incident", now=T0)
        self.assertEqual(grant.status, "requested")
        first = svc.decide(platform("a1"), grant.grant_id, "approve", now=T0)
        self.assertEqual(first.status, "approved")
        second = svc.decide(platform("a2"), grant.grant_id, "approve", now=T0)
        self.assertEqual(second.status, "active")

    def test_requester_cannot_approve(self):
        svc = SupportAccessService(FakeStore())
        grant = svc.request(platform("requester"), "acme", "incident", now=T0)
        with self.assertRaises(SupportAccessError):
            svc.decide(platform("requester"), grant.grant_id, "approve", now=T0)

    def test_deny_sets_denied(self):
        svc = SupportAccessService(FakeStore())
        grant = svc.request(platform(), "acme", "incident", now=T0)
        denied = svc.decide(platform("a3"), grant.grant_id, "deny", reason="not justified", now=T0)
        self.assertEqual(denied.status, "denied")

    def test_expired_grant_cannot_be_approved(self):
        store = FakeStore()
        svc = SupportAccessService(store)
        grant = svc.request(platform(), "acme", "incident", ttl_minutes=1, now=T0)
        with self.assertRaises(SupportAccessError):
            svc.decide(platform("a1"), grant.grant_id, "approve", now=T0 + timedelta(minutes=2))
        self.assertEqual(store.get(grant.grant_id).status, "expired")

    def test_events_recorded(self):
        store = FakeStore()
        svc = SupportAccessService(store)
        grant = svc.request(platform(), "acme", "incident", now=T0)
        svc.decide(platform("a1"), grant.grant_id, "approve", now=T0)
        svc.decide(platform("a2"), grant.grant_id, "approve", now=T0)
        actions = [row[0] for row in store.events]
        self.assertIn("requested", actions)
        self.assertIn("approved", actions)
        self.assertIn("active", actions)

    def test_migration_declares_approval_and_audit_fields(self):
        from pathlib import Path
        text = Path("deploy/sql/111_support_access.sql").read_text(encoding="utf-8")
        for field in ("tenant_support_access", "tenant_support_approvals", "expires_at", "approver_id"):
            self.assertIn(field, text)


if __name__ == "__main__":
    unittest.main()
