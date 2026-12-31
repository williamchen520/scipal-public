"""A1 authorization policy core: allow, deny, aliases, and default deny."""

from __future__ import annotations

import os
import json
import csv
import re
import tempfile
from pathlib import Path
import unittest
from unittest import mock

from flask import Blueprint, Flask

from services.security.authorization import (
    CAPABILITY_ACTION_MAP,
    LEGACY_ACTION_MAP,
    Decision,
    Resource,
    action_aliases,
    authorize,
    effective_actions,
    require_authorization,
    AuthorizationDenied,
    resolve_action,
    CANONICAL_ACTIONS,
)
from services.security.authorization import legacy_actions_for_role
from services.security.enforcement import (
    HIGH_RISK_RESOURCES,
    action_for,
    enforce_request,
    require_service_authorization,
)
from services.security.route_authorization import (
    is_public_mutation,
    public_mutations,
    route_policy,
)
from services.security.route_authorization import authorize_route
from scripts.export_authorization_inventory import ACTION_ALIASES
from services.security.object_acl import ObjectRef, authorize_object, visible_rows
from services.security import policy_audit
from services.security.principal import Principal as RequestPrincipal, bind_principal, set_current
from services.tenancy.capabilities import CAPABILITIES, Principal
from services.tenancy.pg_service import ACTIONS as LEGACY_ACTIONS, ROLE_PERMISSIONS


def principal(role: str = "owner", *, tenant: str = "acme") -> Principal:
    return Principal(user_id="u1", memberships={tenant: role})


class AuthorizationPolicyTest(unittest.TestCase):
    def test_tenant_owner_can_publish_and_manage_members(self):
        user = principal("owner")
        self.assertTrue(authorize(user, "tenant.publish", "tenant:acme").allowed)
        self.assertTrue(authorize(user, "manage_members", "tenant:acme").allowed)
        self.assertTrue(authorize(user, "publish", "tenant:acme").allowed)

    def test_viewer_can_read_but_not_write(self):
        user = principal("viewer")
        read = authorize(user, "read", "tenant:acme")
        write = authorize(user, "write", "tenant:acme")
        self.assertTrue(read.allowed)
        self.assertFalse(write.allowed)
        self.assertEqual(write.reason, "role_denied")

    def test_legacy_and_capability_aliases_resolve(self):
        member = principal("member")
        reviewer = principal("reviewer")
        self.assertTrue(authorize(member, "write_own", "workspace:acme").allowed)
        self.assertTrue(authorize(reviewer, "review_evidence", "tenant:acme").allowed)
        self.assertEqual(resolve_action("tenant.review"), "review")
        self.assertEqual(resolve_action("write_own"), "write")
        self.assertEqual(resolve_action("unknown.action"), None)

    def test_library_scope_is_narrower_than_tenant_scope(self):
        user = Principal(
            user_id="u1",
            memberships={"acme": "viewer"},
            library_tenants={"lib1": "acme"},
        )
        self.assertTrue(authorize(user, "read", "library:lib1").allowed)
        self.assertFalse(authorize(user, "write", "library:lib1").allowed)
        self.assertFalse(authorize(user, "manage_members", "library:lib1").allowed)

    def test_platform_owner_has_platform_scope_only(self):
        root = Principal(user_id="root", platform_role="platform_owner")
        self.assertTrue(authorize(root, "manage_tenant", "platform").allowed)
        self.assertTrue(authorize(root, "platform.tenant.manage", "platform").allowed)
        self.assertFalse(authorize(root, "manage_tenant", "tenant:acme").allowed)

    def test_unknown_action_and_resource_default_deny(self):
        user = principal("owner")
        self.assertFalse(authorize(user, "does.not.exist", "tenant:acme").allowed)
        self.assertEqual(authorize(user, "does.not.exist", "tenant:acme").reason, "unknown_action")
        invalid = authorize(user, "read", "not-a-resource")
        self.assertFalse(invalid.allowed)
        self.assertEqual(invalid.reason, "invalid_resource")
        unknown = authorize(user, "read", Resource("resource", "claim:1"))
        self.assertFalse(unknown.allowed)
        self.assertEqual(unknown.reason, "unknown_resource")

    def test_missing_principal_defaults_to_deny(self):
        result = authorize(None, "read", "tenant:acme")
        self.assertFalse(result.allowed)
        self.assertEqual(result.reason, "missing_principal")
        self.assertEqual(result.actor, "")

    def test_alias_tables_cover_existing_models(self):
        self.assertEqual(set(LEGACY_ACTION_MAP), set(LEGACY_ACTIONS))
        self.assertEqual(set(CAPABILITY_ACTION_MAP), set(CAPABILITIES))
        self.assertEqual(set(action_aliases()), set(LEGACY_ACTION_MAP) | set(CAPABILITY_ACTION_MAP))

    def test_decision_is_serializable(self):
        decision = Decision(True, "allowed", "p", "u1", "read", "tenant:acme")
        self.assertEqual(decision.as_dict()["allowed"], True)
        self.assertEqual(decision.as_dict()["resource"], "tenant:acme")

    def test_effective_actions_are_scope_bounded(self):
        user = Principal(
            user_id="u1",
            memberships={"acme": "tenant_owner"},
            library_tenants={"lib1": "acme"},
        )
        self.assertIn("manage_members", effective_actions(user, Resource("tenant", "acme")))
        self.assertNotIn("manage_tenant", effective_actions(user, Resource("tenant", "acme")))
        self.assertNotIn("manage_members", effective_actions(user, Resource("library", "lib1")))

    def test_legacy_actions_for_role_matches_policy_permission_table(self):
        for role, actions in ROLE_PERMISSIONS.items():
            self.assertEqual(set(legacy_actions_for_role(role)), set(ROLE_PERMISSIONS[role]))
            self.assertEqual(set(legacy_actions_for_role(role)), set(actions))

    def test_require_authorization_raises_with_decision(self):
        with self.assertRaises(AuthorizationDenied) as caught:
            require_authorization(principal("viewer"), "write", "tenant:acme")
        self.assertEqual(caught.exception.decision.reason, "role_denied")


class AuthorizationEnforcementTest(unittest.TestCase):
    def _client(self, role: str):
        app = Flask(__name__)
        bp = Blueprint("claims", __name__)

        @bp.post("/api/claims/x")
        @authorize_route("write", "claims")
        def endpoint():
            return {"ok": True}

        app.register_blueprint(bp)

        @app.before_request
        def _principal():
            set_current(RequestPrincipal(user_id="u1", workspace_id="ws1", roles=(role,)))

        @app.before_request
        def _guard():
            return enforce_request()

        return app.test_client()

    def test_route_guard_allows_owner_and_denies_viewer(self):
        with mock.patch.dict(os.environ, {"SCIPAL_AUTH_REQUIRED": "1"}, clear=False), mock.patch(
            "services.security.enforcement.audit_denial"
        ):
            self.assertEqual(self._client("owner").post("/api/claims/x").status_code, 200)
            self.assertEqual(self._client("viewer").post("/api/claims/x").status_code, 403)

    def test_unclassified_mutating_route_is_denied_by_default(self):
        app = Flask(__name__)
        bp = Blueprint("unknown_route", __name__)

        @bp.post("/api/unknown_route/write")
        def write():
            return {"ok": True}

        app.register_blueprint(bp)

        @app.before_request
        def _principal():
            set_current(RequestPrincipal(user_id="u1", workspace_id="ws1", roles=("owner",)))

        @app.before_request
        def _guard():
            return enforce_request()

        with mock.patch.dict(os.environ, {"SCIPAL_AUTH_REQUIRED": "1"}, clear=False), mock.patch(
            "services.security.enforcement.audit_denial"
        ):
            response = app.test_client().post("/api/unknown_route/write")
        self.assertEqual(response.status_code, 403)
        self.assertIn("unclassified_route", response.get_data(as_text=True))

    def test_route_authorization_metadata_matches_inventory(self):
        root = Path(__file__).resolve().parent.parent
        with (root / "docs/plans/authorization/authorization-inventory.csv").open(encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        expected = {}
        for row in rows:
            if row["method"] in {"POST", "PUT", "PATCH", "DELETE"}:
                expected[(row["method"], row["endpoint"])] = (
                    ACTION_ALIASES[row["action"]],
                    row["resource"],
                )
        actual = {}
        for (method, endpoint), value in expected.items():
            policy = route_policy(method, endpoint)
            self.assertIsNotNone(policy, (method, endpoint))
            actual[(method, endpoint)] = policy
        self.assertEqual(actual, expected)
        self.assertEqual(
            public_mutations(),
            frozenset({
                ("POST", "tenancy.login", "/api/auth/login"),
                ("POST", "webhooks.h5_digest", "/api/webhooks/h5-digest"),
                ("POST", "_desktop_session", "/api/desktop/session"),
            }),
        )
        self.assertTrue(is_public_mutation("POST", "tenancy.login", "/api/auth/login"))

    def test_service_guard_rejects_viewer_before_database(self):
        with mock.patch.dict(os.environ, {"SCIPAL_AUTH_REQUIRED": "1"}, clear=False), mock.patch(
            "services.security.enforcement.audit_denial"
        ):
            with bind_principal(RequestPrincipal(user_id="u1", workspace_id="ws1", roles=("viewer",))):
                with self.assertRaises(AuthorizationDenied):
                    require_service_authorization("write")
            with bind_principal(RequestPrincipal(user_id="u1", workspace_id="ws1", roles=("owner",))):
                self.assertIsNotNone(require_service_authorization("write"))

    def test_claims_service_rejects_viewer_before_database(self):
        from services.claims import service as claims_service

        with mock.patch.dict(os.environ, {"SCIPAL_AUTH_REQUIRED": "1"}, clear=False), mock.patch(
            "services.security.enforcement.audit_denial"
        ), bind_principal(RequestPrincipal(user_id="u1", workspace_id="ws1", roles=("viewer",))):
            with self.assertRaises(AuthorizationDenied):
                claims_service.create_claim(data={"workspace_id": "ws1", "claim_text": "x"})

    def test_arbitration_service_rejects_viewer_before_database(self):
        from services.arbitration.service import ArbitrationService

        with mock.patch.dict(os.environ, {"SCIPAL_AUTH_REQUIRED": "1"}, clear=False), mock.patch(
            "services.security.enforcement.audit_denial"
        ), bind_principal(RequestPrincipal(user_id="u1", workspace_id="ws1", roles=("viewer",))):
            with self.assertRaises(AuthorizationDenied):
                ArbitrationService(store=object()).transition_case("case_1", "accept", actor="u1")

    def test_rag_finalization_rejects_viewer_before_database(self):
        from services.rag_control.finalization import finalize

        with mock.patch.dict(os.environ, {"SCIPAL_AUTH_REQUIRED": "1"}, clear=False), mock.patch(
            "services.security.enforcement.audit_denial"
        ), bind_principal(RequestPrincipal(user_id="u1", workspace_id="ws1", roles=("viewer",))):
            with self.assertRaises(AuthorizationDenied):
                finalize(multi_run_id="run_1", decision="accept", note="", finalized_by="u1")

    def test_bio_case_service_rejects_viewer_before_database(self):
        from services.runtime.bio_cases import BioCaseRegistry

        with mock.patch.dict(os.environ, {"SCIPAL_AUTH_REQUIRED": "1"}, clear=False), mock.patch(
            "services.security.enforcement.audit_denial"
        ), bind_principal(RequestPrincipal(user_id="u1", workspace_id="ws1", roles=("viewer",))):
            with self.assertRaises(AuthorizationDenied):
                BioCaseRegistry().create_case("ws1", "u1", {})

    def test_tenancy_service_rejects_viewer_before_database(self):
        from services.tenancy import service as tenancy_service

        with mock.patch.dict(os.environ, {"SCIPAL_AUTH_REQUIRED": "1"}, clear=False), mock.patch(
            "services.security.enforcement.audit_denial"
        ), bind_principal(RequestPrincipal(user_id="u1", workspace_id="ws1", roles=("viewer",))):
            with self.assertRaises(AuthorizationDenied):
                tenancy_service.add_member("ws1", "u2", "owner", actor_user_id="u1")

    def test_import_service_rejects_viewer_before_database(self):
        from services.imports import session as import_session

        with mock.patch.dict(os.environ, {"SCIPAL_AUTH_REQUIRED": "1"}, clear=False), mock.patch(
            "services.security.enforcement.audit_denial"
        ), bind_principal(RequestPrincipal(user_id="u1", workspace_id="ws1", roles=("viewer",))):
            with self.assertRaises(AuthorizationDenied):
                import_session.create_import(
                    tenant_id="acme", library_id="lib1", origin="manual", items=[]
                )

    def test_plugin_runner_rejects_viewer_before_registry(self):
        from services.plugins.runner import PluginRunner

        with mock.patch.dict(os.environ, {"SCIPAL_AUTH_REQUIRED": "1"}, clear=False), mock.patch(
            "services.security.enforcement.audit_denial"
        ), bind_principal(RequestPrincipal(user_id="u1", workspace_id="ws1", roles=("viewer",))):
            with self.assertRaises(AuthorizationDenied):
                PluginRunner(registry=object()).run("plugin", {})

    def test_object_acl_owner_workspace_visibility_and_default_deny(self):
        owner = RequestPrincipal(user_id="u1", workspace_id="ws1", kind="user")
        same_workspace = RequestPrincipal(user_id="u2", workspace_id="ws1", kind="user")
        other_workspace = RequestPrincipal(user_id="u1", workspace_id="ws2", kind="user")
        private = ObjectRef("claim", "c1", "ws1", "u1", "private")
        workspace_visible = ObjectRef("claim", "c1", "ws1", "u1", "workspace")
        self.assertTrue(authorize_object(owner, "read", private).allowed)
        self.assertFalse(authorize_object(same_workspace, "read", private).allowed)
        self.assertTrue(authorize_object(same_workspace, "read", workspace_visible).allowed)
        self.assertTrue(authorize_object(same_workspace, "read", workspace_visible).reason == "visible_in_workspace")
        self.assertFalse(authorize_object(other_workspace, "read", private).allowed)
        self.assertEqual(authorize_object(owner, "unknown", private).reason, "unknown_action")

    def test_object_acl_visible_rows_filters_list_results(self):
        user = RequestPrincipal(user_id="u1", workspace_id="ws1", kind="user")
        rows = [
            {"claim_id": "c1", "workspace_id": "ws1", "owner_id": "u1"},
            {"claim_id": "c2", "workspace_id": "ws1", "owner_id": "other"},
            {"claim_id": "c3", "workspace_id": "ws2", "owner_id": "u1"},
        ]
        visible = visible_rows(user, rows, resource_type="claim")
        self.assertEqual([row["claim_id"] for row in visible], ["c1"])


class PolicyAuditTests(unittest.TestCase):
    def setUp(self):
        policy_audit.reset_policy_metrics()

    def test_rollout_mode_defaults_to_enforce_and_rejects_unknown_values(self):
        with mock.patch.dict(os.environ, {"SCIPAL_AUTHZ_ROLLOUT_MODE": ""}, clear=False):
            self.assertEqual(policy_audit.rollout_mode(), "enforce")
        with mock.patch.dict(os.environ, {"SCIPAL_AUTHZ_ROLLOUT_MODE": "shadow"}, clear=False):
            self.assertEqual(policy_audit.rollout_mode(), "shadow")
        with mock.patch.dict(os.environ, {"SCIPAL_AUTHZ_ROLLOUT_MODE": "silent-off"}, clear=False):
            self.assertEqual(policy_audit.rollout_mode(), "enforce")

    def test_policy_metrics_include_allow_and_deny_reasons(self):
        from types import SimpleNamespace

        policy_audit.record_policy_decision(
            layer="route",
            decision=SimpleNamespace(allowed=False, reason="role_denied"),
            action="write",
            resource="ws_1",
            actor_id="viewer",
            workspace_id="ws_1",
            audit=False,
        )
        policy_audit.record_policy_decision(
            layer="route",
            decision=SimpleNamespace(allowed=True, reason="allowed"),
            action="read",
            resource="ws_1",
            actor_id="owner",
            workspace_id="ws_1",
            audit=False,
        )
        metrics = policy_audit.policy_metrics()
        self.assertEqual(metrics["allowed"], 1)
        self.assertEqual(metrics["denied"], 1)
        reasons = {(item["result"], item["reason"]) for item in metrics["buckets"]}
        self.assertIn(("denied", "role_denied"), reasons)
        self.assertIn(("allowed", "allowed"), reasons)

    def test_shadow_mode_observes_denial_without_blocking(self):
        client = AuthorizationEnforcementTest()._client("viewer")
        with mock.patch.dict(
            os.environ,
            {"SCIPAL_AUTH_REQUIRED": "1", "SCIPAL_AUTHZ_ROLLOUT_MODE": "shadow"},
            clear=False,
        ), mock.patch("services.security.enforcement.audit_denial"):
            response = client.post("/api/claims/x")
        self.assertEqual(response.status_code, 200)
        metrics = policy_audit.policy_metrics()
        self.assertGreaterEqual(metrics["denied"], 1)

    def test_policy_metrics_persist_decisions_as_jsonl(self):
        from types import SimpleNamespace

        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(
            os.environ, {"SCIPAL_AUTHZ_METRICS_PATH": f"{tmp}/policy.jsonl"}, clear=False,
        ):
            policy_audit.record_policy_decision(
                layer="route",
                decision=SimpleNamespace(allowed=False, reason="role_denied"),
                action="write",
                resource="ws_1",
                actor_id="viewer",
                workspace_id="ws_1",
                audit=False,
            )
            metrics = policy_audit.policy_metrics()
            with open(f"{tmp}/policy.jsonl", encoding="utf-8") as handle:
                lines = [line for line in handle if line.strip()]
        self.assertEqual(metrics["persisted_total"], 1)
        self.assertEqual(len(lines), 1)
        payload = json.loads(lines[0])
        self.assertEqual(payload["layer"], "route")
        self.assertEqual(payload["result"], "denied")
        self.assertEqual(payload["reason"], "role_denied")

    def test_shadow_denial_threshold_emits_alert_state(self):
        from types import SimpleNamespace

        with mock.patch.dict(
            os.environ,
            {
                "SCIPAL_AUTHZ_ROLLOUT_MODE": "shadow",
                "SCIPAL_AUTHZ_SHADOW_ALERT_THRESHOLD": "1",
                "SCIPAL_AUTHZ_SHADOW_ALERT_WINDOW_SECONDS": "60",
            },
            clear=False,
        ), mock.patch("services.security.policy_audit._emit_shadow_alert") as emit:
            policy_audit.record_policy_decision(
                layer="route",
                decision=SimpleNamespace(allowed=False, reason="role_denied"),
                action="write",
                resource="ws_1",
                actor_id="viewer",
                workspace_id="ws_1",
                audit=False,
            )
            alerts = policy_audit.policy_alerts()
        self.assertEqual(alerts[0]["rule"], "authz_shadow_denials")
        self.assertEqual(alerts[0]["count"], 1)
        emit.assert_called_once()


class LegacyCallerCleanupTests(unittest.TestCase):
    def test_route_callers_use_canonical_authorization_actions(self):
        root = Path(__file__).resolve().parent.parent
        legacy = (
            "read_workspace", "write_own", "write_workspace",
            "read_all", "copy", "review_evidence", "finalize_review",
        )
        for relative in (
            "routes/code_libraries.py",
            "routes/libraries.py",
            "routes/rag_control.py",
            "routes/tenancy.py",
            "services/tenancy/web.py",
        ):
            text = (root / relative).read_text(encoding="utf-8")
            for action in legacy:
                self.assertNotIn(f'"{action}"', text, (relative, action))


class AuthorizationMatrixTests(unittest.TestCase):
    def test_high_risk_inventory_has_owner_allow_and_viewer_deny(self):
        root = Path(__file__).resolve().parent.parent
        with (root / "docs/plans/authorization/authorization-inventory.csv").open(encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        high = [row for row in rows if row.get("risk") == "high"]
        self.assertEqual(len(high), 205)
        owner = Principal(user_id="owner", memberships={"ws": "owner"})
        viewer = Principal(user_id="viewer", memberships={"ws": "viewer"})
        for row in high:
            rule = re.sub(r"<[^>]+>", "x", row["rule"])
            action = action_for(row["method"], rule)
            self.assertIn(row["resource"], HIGH_RISK_RESOURCES, rule)
            self.assertIn(action, CANONICAL_ACTIONS, rule)
            self.assertTrue(authorize(owner, action, "workspace:ws").allowed, (rule, action))
            self.assertFalse(authorize(viewer, action, "workspace:ws").allowed, (rule, action))

    def test_object_acl_matrix_denies_cross_workspace_and_private_non_owner(self):
        owner = RequestPrincipal(user_id="owner", workspace_id="ws1", kind="user")
        same_workspace = RequestPrincipal(user_id="other", workspace_id="ws1", kind="user")
        other_workspace = RequestPrincipal(user_id="owner", workspace_id="ws2", kind="user")
        for resource_type in ("claim", "artifact", "arbitration_case", "hypothesis"):
            private = ObjectRef(resource_type, "id", "ws1", "owner", "private")
            self.assertTrue(authorize_object(owner, "read", private).allowed)
            self.assertTrue(authorize_object(owner, "write", private).allowed)
            self.assertFalse(authorize_object(same_workspace, "read", private).allowed)
            self.assertFalse(authorize_object(same_workspace, "write", private).allowed)
            self.assertFalse(authorize_object(other_workspace, "read", private).allowed)

    def test_f5_visible_rows_workspace_scope_for_project_experiment_import(self):
        user = RequestPrincipal(user_id="u1", workspace_id="ws1", kind="user")
        for resource_type, owner_key in (
            ("project", "owner_user_id"),
            ("experiment", "owner_user_id"),
            ("import", "created_by"),
        ):
            rows = [
                {"id": "same", "workspace_id": "ws1", owner_key: "other"},
                {"id": "other", "workspace_id": "ws2", owner_key: "u1"},
            ]
            visible = visible_rows(
                user,
                rows,
                resource_type=resource_type,
                owner_key=owner_key,
                default_visibility="workspace",
            )
            self.assertEqual([row["id"] for row in visible], ["same"], resource_type)


if __name__ == "__main__":
    unittest.main()
