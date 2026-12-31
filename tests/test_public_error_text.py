"""L-6: 5xx responses must not echo internal exception text."""

from __future__ import annotations

import ast
import os
import unittest
from pathlib import Path
from unittest import mock

from flask import Flask

from routes.guard import build_guard_blueprint
from routes.qa import build_qa_blueprint


ROOT = Path(__file__).resolve().parents[1]


class RouteFiveXxSourceTests(unittest.TestCase):
    def test_routes_do_not_embed_str_in_5xx_returns(self) -> None:
        offenders = []
        for path in sorted((ROOT / "routes").glob("*.py")):
            source = path.read_text(encoding="utf-8")
            try:
                tree = ast.parse(source)
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                if not isinstance(node, ast.Return) or node.value is None:
                    continue
                value = node.value
                if not (
                    isinstance(value, ast.Tuple)
                    and len(value.elts) >= 2
                    and isinstance(value.elts[1], ast.Constant)
                    and isinstance(value.elts[1].value, int)
                ):
                    continue
                if value.elts[1].value not in {500, 502, 503, 504}:
                    continue
                segment = ast.get_source_segment(source, value) or ""
                if "str(" in segment:
                    offenders.append(f"{path.name}:{node.lineno}")
        self.assertEqual(offenders, [])


class PublicErrorBehaviorTests(unittest.TestCase):
    def test_guard_5xx_hides_exception_text(self) -> None:
        class BoomGuard:
            def check(self, text):
                raise RuntimeError("secret-token-xyz")

        app = Flask(__name__)
        app.register_blueprint(
            build_guard_blueprint(get_guard=lambda: BoomGuard(), log=app.logger)
        )
        response = app.test_client().post(
            "/api/guard/check", json={"text": "a long enough text for guard check"}
        )
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.get_json()["error"], "guard check failed")
        self.assertNotIn("secret-token-xyz", response.get_data(as_text=True))

    def test_qa_5xx_hides_exception_text(self) -> None:
        class BoomQA:
            def ask(self, **kwargs):
                raise RuntimeError("secret-token-xyz")

        class DummyRetriever:
            pass

        class DummyTasks:
            pass

        app = Flask(__name__)
        app.register_blueprint(
            build_qa_blueprint(
                get_qa_service=lambda: BoomQA(),
                get_retriever=lambda: DummyRetriever(),
                get_task_manager=lambda: DummyTasks(),
                db_path=":memory:",
            )
        )
        with mock.patch.dict(
            os.environ,
            {"SCIPAL_AUTH_REQUIRED": "0"},
            clear=False,
        ):
            response = app.test_client().post(
                "/api/qa/ask", json={"question": "what?"}
            )
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.get_json()["error"], "问答失败")
        self.assertNotIn("secret-token-xyz", response.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
