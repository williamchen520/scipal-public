"""DSH-SciPal boundary governance checks (P0)."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from flask import Flask, g

from mcp_server._env import load_api_env_file, load_harness_env_file
from plugins.data_sandbox.routes import build_data_blueprint
from routes.agent_tasks import build_agent_tasks_blueprint
from routes.hypotheses import build_hypotheses_blueprint
from routes.systematic_review import build_systematic_review_blueprint
from scripts.check_invariants import run as run_invariants
from scripts.check_boundaries import check_map
from scripts.check_dsh_secret_exposure import check as check_dsh_secret_exposure
from scripts.dsh_bridge_smoke import parse_dsh_version
from scripts.precheck_dsh_bundle import Checks, check_dsh_version
from services.security.human_action import HEADER, TOKEN_ENV, install_human_action_gate
from services.security.principal import Principal, set_current

ROOT = Path(__file__).resolve().parent.parent
POLICY = ROOT / "packages" / "dsh-scipal" / "mcp-boundary.json"
CONTRACT = ROOT / "packages" / "dsh-scipal" / "bridge-contract.json"
CORDIS = ROOT / "packages" / "dsh-scipal" / "cordis.patch.yml"


def _principal_for(kind: str) -> Principal:
    return Principal(user_id="agent_1" if kind == "agent" else "alice", workspace_id="ws_default", kind=kind, owner="alice")


class HypothesisHumanGateTest(unittest.TestCase):
    def _client(self, kind: str, *, human_header: str | None = None):
        app = Flask(__name__)
        app.register_blueprint(build_hypotheses_blueprint())

        @app.before_request
        def _set_principal():
            set_current(_principal_for(kind))

        return app.test_client(), {"headers": {HEADER: human_header} if human_header else {}}

    def test_agent_cannot_review_reopen_assess_or_promote(self):
        actions = {
            "review": {"candidate_id": "cand_1", "status": "accepted"},
            "reopen": {"candidate_id": "cand_1"},
            "assess": {"status": "supported"},
            "promote": {"candidate_id": "cand_1", "claim_text": "claim"},
        }
        with mock.patch.dict(os.environ, {TOKEN_ENV: "secret"}), \
             mock.patch("routes.hypotheses.registry.get_hypothesis", return_value={"workspace_id": "ws_default"}), \
             mock.patch("routes.hypotheses.registry.assess", return_value={}), \
             mock.patch("routes.hypotheses.candidates.review", return_value={}), \
             mock.patch("routes.hypotheses.candidates.reopen", return_value={}), \
             mock.patch("routes.hypotheses.candidates.promote_candidate", return_value={}), \
             mock.patch("services.security.human_action._audit_denial"):
            for action, extra in actions.items():
                client, kwargs = self._client("agent")
                response = client.post("/api/hypotheses/h1/actions", json={"action": action, **extra}, **kwargs)
                self.assertEqual(response.status_code, 403, action)

    def test_agent_with_human_header_can_promote(self):
        with mock.patch.dict(os.environ, {TOKEN_ENV: "secret"}), \
             mock.patch("routes.hypotheses.registry.get_hypothesis", return_value={"workspace_id": "ws_default"}), \
             mock.patch("routes.hypotheses.candidates.promote_candidate", return_value={}) as promote:
            client, kwargs = self._client("agent", human_header="secret")
            response = client.post(
                "/api/hypotheses/h1/actions",
                json={"action": "promote", "candidate_id": "cand_1", "claim_text": "human text"},
                **kwargs,
            )
            self.assertEqual(response.status_code, 200)
            promote.assert_called_once()

    def test_agent_can_still_add_version(self):
        with mock.patch.dict(os.environ, {TOKEN_ENV: "secret"}), \
             mock.patch("routes.hypotheses.registry.get_hypothesis", return_value={"workspace_id": "ws_default"}), \
             mock.patch("routes.hypotheses.registry.add_version", return_value={}):
            client, _ = self._client("agent")
            response = client.post(
                "/api/hypotheses/h1/actions",
                json={"action": "add_version", "statement": "new statement"},
            )
            self.assertEqual(response.status_code, 200)


class AgentTaskHumanGateTest(unittest.TestCase):
    def _client(self, kind: str, *, human_header: str | None = None):
        app = Flask(__name__)
        app.register_blueprint(build_agent_tasks_blueprint())

        @app.before_request
        def _set_principal():
            set_current(_principal_for(kind))

        return app.test_client(), {"headers": {HEADER: human_header} if human_header else {}}

    def test_agent_cannot_decide_waiting_task(self):
        with mock.patch.dict(os.environ, {TOKEN_ENV: "secret"}), \
             mock.patch("services.scheduler.hitl.decide", return_value={"task": {"task_id": "t1", "status": "queued"}}) as decide, \
             mock.patch("services.security.human_action._audit_denial"):
            client, kwargs = self._client("agent")
            response = client.post("/api/agent-tasks/t1/decision", json={"decision": "approve"}, **kwargs)
            self.assertEqual(response.status_code, 403)
            decide.assert_not_called()

    def test_user_can_decide_waiting_task(self):
        with mock.patch("services.scheduler.hitl.decide", return_value={"task": {"task_id": "t1", "status": "queued"}}):
            client, kwargs = self._client("user")
            response = client.post("/api/agent-tasks/t1/decision", json={"decision": "approve"}, **kwargs)
            self.assertEqual(response.status_code, 200)

    def test_personal_self_approval_flag_is_passed_to_decide(self):
        with mock.patch("services.scheduler.hitl.decide", return_value={"task": {"task_id": "t1", "status": "queued"}}) as decide:
            client, kwargs = self._client("user")
            response = client.post(
                "/api/agent-tasks/t1/decision",
                json={"decision": "approve", "personal_self_approval": True},
                **kwargs,
            )
            self.assertEqual(response.status_code, 200)
            self.assertTrue(decide.call_args.kwargs["personal_self_approval"])


class InvariantCoverageTest(unittest.TestCase):
    def test_repo_i9_is_not_skipped(self):
        result = run_invariants(ROOT)
        by_id = {item["id"]: item for item in result["results"]}
        self.assertEqual(by_id["I9"]["status"], "pass")

    def test_mounted_mcp_surface_has_no_direct_secret_exposure(self):
        self.assertEqual(check_dsh_secret_exposure(), [])


class BoundaryMapCoverageTest(unittest.TestCase):
    def test_current_boundary_map_has_no_errors(self) -> None:
        data = json.loads((ROOT / "docs" / "architecture" / "boundary-map.json").read_text(encoding="utf-8"))
        errors = [item for item in check_map(data) if item["severity"] == "error"]
        self.assertEqual(errors, [])
        checks = {item["id"]: item for item in data["checks"]}
        self.assertEqual(checks["mcp-direct-db-readonly"]["severity"], "error")
        self.assertIn("site-runner-no-control-db", checks)
        self.assertIn("dsh-no-direct-db", checks)

    def test_site_runner_direct_db_import_is_detected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "services" / "runtime" / "site_runner.py"
            target.parent.mkdir(parents=True)
            target.write_text("import psycopg\n", encoding="utf-8")
            with mock.patch("scripts.check_boundaries.ROOT", root):
                findings = check_map({
                    "checks": [{
                        "id": "site-runner-no-control-db",
                        "severity": "error",
                        "paths": ["services/runtime/site_runner.py"],
                        "forbidden_imports": ["psycopg"],
                    }]
                })
        self.assertEqual(len(findings), 1)
        self.assertIn("forbidden import", findings[0]["message"])


class DataArtifactHumanGateTest(unittest.TestCase):
    def test_agent_cannot_update_data_artifact(self):
        with tempfile.TemporaryDirectory() as tmp, \
             mock.patch.dict(os.environ, {TOKEN_ENV: "secret", "SCIPAL_DATA_ROOT": tmp}), \
             mock.patch("services.security.human_action._audit_denial"):
            app = Flask(__name__)
            app.register_blueprint(build_data_blueprint(db_path=Path(tmp) / "x.db", log=app.logger))

            @app.before_request
            def _set_context():
                g.owner = "alice"
                set_current(_principal_for("agent"))

            install_human_action_gate(app, path_prefix="/api/data/artifacts/", methods=("PUT",))
            response = app.test_client().put(
                "/api/data/artifacts/a1", json={"project_id": "p1", "content": "x"}
            )
        self.assertEqual(response.status_code, 403)


class SystematicReviewHumanGateTest(unittest.TestCase):
    def _client(self, kind: str):
        app = Flask(__name__)
        app.register_blueprint(build_systematic_review_blueprint(db_path="unused", log=app.logger))

        @app.before_request
        def _set_context():
            g.owner = "alice"
            set_current(_principal_for(kind))

        return app.test_client()

    def test_agent_cannot_screen_or_adjudicate(self):
        with mock.patch.dict(os.environ, {TOKEN_ENV: "secret"}), \
             mock.patch("services.security.human_action._audit_denial"), \
             mock.patch("routes.systematic_review.pg_systematic.can_access", return_value=True), \
             mock.patch("routes.systematic_review.pg_systematic.screen") as screen, \
             mock.patch("routes.systematic_review.pg_systematic.adjudicate") as adjudicate:
            client = self._client("agent")
            self.assertEqual(client.post(
                "/api/review-projects/p1/screen",
                json={"paper_id": "paper_1", "decision": "include"},
            ).status_code, 403)
            self.assertEqual(client.post(
                "/api/review-projects/p1/adjudicate",
                json={"paper_id": "paper_1", "decision": "include"},
            ).status_code, 403)
            screen.assert_not_called()
            adjudicate.assert_not_called()

    def test_user_can_screen(self):
        with mock.patch("routes.systematic_review.pg_systematic.can_access", return_value=True), \
             mock.patch("routes.systematic_review.pg_systematic.screen"), \
             mock.patch("routes.systematic_review.pg_systematic.prisma", return_value={}), \
             mock.patch("routes.systematic_review.pg_systematic.log_event"), \
             mock.patch("routes.systematic_review.notifications.notify"):
            response = self._client("user").post(
                "/api/review-projects/p1/screen",
                json={"paper_id": "paper_1", "decision": "include"},
            )
        self.assertEqual(response.status_code, 200)


class DshVersionTest(unittest.TestCase):
    def test_parse_version_output(self):
        self.assertEqual(parse_dsh_version("v24.22.3"), "24.22.3")
        self.assertEqual(parse_dsh_version("DeepSeek Harness 24.21.0"), "24.21.0")
        self.assertEqual(parse_dsh_version("no version here"), "")

    def test_precheck_requires_matching_dsh_version(self):
        with mock.patch(
            "scripts.precheck_dsh_bundle.installed_dsh_version", return_value="24.22.3"
        ):
            ok = Checks()
            check_dsh_version(ok)
        self.assertTrue(ok.ok)
        with mock.patch(
            "scripts.precheck_dsh_bundle.installed_dsh_version", return_value="24.21.0"
        ):
            bad = Checks()
            check_dsh_version(bad)
        self.assertFalse(bad.ok)


class McpEnvIsolationTest(unittest.TestCase):
    def test_api_env_file_does_not_copy_database_dsns(self):
        with tempfile.TemporaryDirectory() as tmp:
            env_file = Path(tmp) / "api.env"
            env_file.write_text(
                "\n".join([
                    "SCIPAL_API_BASE=http://127.0.0.1:5000",
                    "SCIPAL_API_TOKEN=example-api-token",
                    "SCIPAL_CORE_DSN=postgresql://secret@example/core",
                    "SCIPAL_CODE_DSN=postgresql://secret@example/code",
                ]) + "\n",
                encoding="utf-8",
            )
            with mock.patch.dict(os.environ, {"SCIPAL_API_ENV_FILE": str(env_file)}, clear=True):
                loaded = load_api_env_file()
                self.assertIn("SCIPAL_API_BASE", loaded)
                self.assertIn("SCIPAL_API_TOKEN", loaded)
                self.assertEqual(os.environ["SCIPAL_API_TOKEN"], "example-api-token")
                self.assertNotIn("SCIPAL_CORE_DSN", os.environ)
                self.assertNotIn("SCIPAL_CODE_DSN", os.environ)

    def test_api_only_servers_use_safe_env_loader(self):
        for name in ("artifact_server.py", "code_server.py", "hypothesis_server.py", "paper_server.py", "scheduler_server.py"):
            text = (ROOT / "mcp_server" / name).read_text(encoding="utf-8")
            self.assertIn("load_api_env_file", text, name)
            self.assertNotIn("SCIPAL_CORE_DSN", text, name)
            self.assertNotIn("SCIPAL_CODE_DSN", text, name)

    def test_harness_env_file_loads_only_dedicated_harness_dsn(self):
        with tempfile.TemporaryDirectory() as tmp:
            env_file = Path(tmp) / "harness.env"
            env_file.write_text(
                "\n".join([
                    "SCIPAL_HARNESS_DSN=postgresql://harness-role@example/harness",
                    "SCIPAL_CORE_DSN=postgresql://core-role@example/core",
                    "SCIPAL_PG_DSN=postgresql://other@example/pg",
                ]) + "\n",
                encoding="utf-8",
            )
            with mock.patch.dict(
                os.environ,
                {"SCIPAL_API_ENV_FILE": str(env_file)},
                clear=True,
            ):
                loaded = load_harness_env_file()
                self.assertIn("SCIPAL_HARNESS_DSN", loaded)
                self.assertNotIn("SCIPAL_CORE_DSN", os.environ)
                self.assertNotIn("SCIPAL_PG_DSN", os.environ)


class McpBoundarySurfaceTest(unittest.TestCase):
    def _load_module(self, script: str):
        path = ROOT / script
        name = "surface_" + path.stem
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(module)
        return module

    def test_mounted_servers_and_tools_match_policy(self):
        policy = json.loads(POLICY.read_text(encoding="utf-8"))
        contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
        mounted = set(re.findall(r"^\s*serverName:\s*([^\s]+)", CORDIS.read_text(encoding="utf-8"), re.M))
        self.assertEqual(mounted, set(policy["mounted_servers"]))
        self.assertEqual(mounted, {item["server"] for item in contract["servers"]})
        self.assertEqual(len(contract["servers"]), 11)
        for item in contract["servers"]:
            self.assertEqual(set(item["tools"]), set(policy["allowed_tools"][item["server"]]), item["server"])
        for item in policy["human_gated"]:
            self.assertIn(item["tool"], policy["allowed_tools"][item["server"]])
        by_server = {item["server"]: item["script"] for item in contract["servers"]}
        for server, script in by_server.items():
            module = self._load_module(script)
            tools = asyncio.run(module.mcp.list_tools())
            self.assertEqual(
                sorted(tool.name for tool in tools),
                sorted(policy["allowed_tools"][server]),
                server,
            )

    def test_no_code_server_dsn_exception_remains(self):
        policy = json.loads(POLICY.read_text(encoding="utf-8"))
        self.assertEqual(policy.get("dsn_exceptions") or [], [])
        source = (ROOT / "mcp_server" / "code_server.py").read_text(encoding="utf-8")
        self.assertNotIn("psycopg", source)
        self.assertNotIn("code_rag", source)
        self.assertNotIn("SCIPAL_CODE_DSN", source)

    def test_allowed_write_tools_are_declared_and_not_human_gated(self):
        policy = json.loads(POLICY.read_text(encoding="utf-8"))
        allowed = policy["allowed_tools"]
        for server, tools in policy.get("allowed_write_tools", {}).items():
            self.assertIn(server, allowed, server)
            for tool in tools:
                self.assertIn(tool, allowed[server], f"{server}/{tool}")
        human_tools = {(item["server"], item["tool"]) for item in policy["human_gated"]}
        write_tools = {
            (server, tool)
            for server, tools in policy.get("allowed_write_tools", {}).items()
            for tool in tools
        }
        self.assertFalse(human_tools & write_tools)

    def test_harness_evaluate_run_is_human_gated(self):
        policy = json.loads(POLICY.read_text(encoding="utf-8"))
        self.assertNotIn(
            "harness_evaluate_run",
            policy.get("allowed_write_tools", {}).get("scipal-harness", []),
        )
        human_tools = {
            (item["server"], item["tool"]) for item in policy["human_gated"]
        }
        self.assertIn(("scipal-harness", "harness_evaluate_run"), human_tools)

    def test_version_lock_doc_matches_contract(self):
        contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
        lock_text = (ROOT / "docs" / "ops" / "DSH-version-lock.md").read_text(encoding="utf-8")
        match = re.search(r"DSH:\s+(\d+\.\d+\.\d+)", lock_text)
        self.assertIsNotNone(match)
        self.assertEqual(match.group(1), contract["tested_dsh_version"])


if __name__ == "__main__":
    unittest.main()
