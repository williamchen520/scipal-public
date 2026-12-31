"""NS-06: public error response rules (4xx business text, 5xx fixed text)."""

from __future__ import annotations

import ast
import unittest
from pathlib import Path

from flask import Flask

from contracts.public_error import (
    DEFAULT_PUBLIC_5XX_ERROR,
    normalize_status,
    public_error,
)
from routes.agent_tasks import _error as agent_task_error

ROOT = Path(__file__).resolve().parents[1]


def _error_values(node: ast.AST) -> list[ast.AST]:
    values: list[ast.AST] = []
    for sub in ast.walk(node):
        if not isinstance(sub, ast.Dict):
            continue
        for key, value in zip(sub.keys, sub.values):
            if isinstance(key, ast.Constant) and key.value == "error":
                values.append(value)
    return values


def _calls_public_error(function: ast.AST) -> bool:
    return any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "public_error"
        for node in ast.walk(function)
    )


def _broad_exception(exc_type: ast.AST | None) -> bool:
    if isinstance(exc_type, ast.Name):
        return exc_type.id in {"Exception", "BaseException"}
    if isinstance(exc_type, ast.Tuple):
        return any(_broad_exception(item) for item in exc_type.elts)
    return False


class PublicErrorRuleTests(unittest.TestCase):
    def test_5xx_is_fixed_and_nested_error_fields_are_redacted(self) -> None:
        payload, status = public_error(
            {
                "error": "secret path C:/private",
                "code": "harness_unavailable",
                "data": {
                    "error": "nested secret",
                    "detail": "db password",
                    "items": [{"message": "internal stack"}],
                },
            },
            503,
        )
        self.assertEqual(status, 503)
        self.assertEqual(payload["error"], DEFAULT_PUBLIC_5XX_ERROR)
        self.assertEqual(payload["code"], "harness_unavailable")
        self.assertEqual(payload["data"]["error"], DEFAULT_PUBLIC_5XX_ERROR)
        self.assertEqual(payload["data"]["detail"], DEFAULT_PUBLIC_5XX_ERROR)
        self.assertEqual(payload["data"]["items"][0]["message"], DEFAULT_PUBLIC_5XX_ERROR)

    def test_4xx_business_message_is_preserved(self) -> None:
        for code in (400, 401, 403, 404, 409, 422, 429):
            payload = {"ok": False, "error": "title is required", "details": {"field": "title"}}
            kept, status = public_error(payload, code)
            self.assertEqual(status, code)
            self.assertIs(kept, payload)

    def test_invalid_status_becomes_500_and_is_redacted(self) -> None:
        for bad in (None, "not-a-number", 200, 999):
            payload, status = public_error({"error": "secret"}, bad)
            self.assertEqual(status, 500)
            self.assertEqual(payload["error"], DEFAULT_PUBLIC_5XX_ERROR)

    def test_normalize_status_keeps_valid_error_codes(self) -> None:
        self.assertEqual(normalize_status(404), 404)
        self.assertEqual(normalize_status(599), 599)
        self.assertEqual(normalize_status(600), 500)

    def test_custom_fallback_is_used_for_5xx(self) -> None:
        payload, status = public_error(
            {"error": "secret"}, 503, fallback="materialization request failed"
        )
        self.assertEqual(status, 503)
        self.assertEqual(payload["error"], "materialization request failed")

    def test_route_error_helper_keeps_4xx_and_redacts_5xx(self) -> None:
        app = Flask(__name__)
        with app.test_request_context():
            ok_response, ok_status = agent_task_error("mode must be research or engineering", 400)
            self.assertEqual(ok_status, 400)
            self.assertEqual(ok_response.get_json()["error"], "mode must be research or engineering")
            safe_response, safe_status = agent_task_error("secret-token-xyz", 500)
            self.assertEqual(safe_status, 500)
            self.assertEqual(safe_response.get_json()["error"], DEFAULT_PUBLIC_5XX_ERROR)
            self.assertNotIn("secret-token-xyz", safe_response.get_data(as_text=True))


class PublicErrorStaticScanTests(unittest.TestCase):
    def _routes(self):
        for path in sorted((ROOT / "routes").glob("*.py")):
            source = path.read_text(encoding="utf-8")
            try:
                tree = ast.parse(source)
            except SyntaxError:
                continue
            yield path, tree

    def test_literal_5xx_errors_are_string_literals(self) -> None:
        offenders: list[str] = []
        for path, tree in self._routes():
            for node in ast.walk(tree):
                if not isinstance(node, ast.Return) or not isinstance(node.value, ast.Tuple):
                    continue
                if len(node.value.elts) < 2:
                    continue
                status = node.value.elts[1]
                if not (
                    isinstance(status, ast.Constant)
                    and isinstance(status.value, int)
                    and status.value >= 500
                ):
                    continue
                for value in _error_values(node.value.elts[0]):
                    if not (isinstance(value, ast.Constant) and isinstance(value.value, str)):
                        offenders.append(f"{path.name}:{node.lineno}")
        self.assertEqual(offenders, [])

    def test_dynamic_status_error_text_goes_through_public_error(self) -> None:
        offenders: list[str] = []
        for path, tree in self._routes():
            for function in [
                node
                for node in ast.walk(tree)
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            ]:
                helper_used = _calls_public_error(function)
                for node in ast.walk(function):
                    if not isinstance(node, ast.Return) or not isinstance(node.value, ast.Tuple):
                        continue
                    if len(node.value.elts) < 2:
                        continue
                    status = node.value.elts[1]
                    if isinstance(status, ast.Constant):
                        continue
                    for value in _error_values(node.value.elts[0]):
                        if isinstance(value, ast.Constant) and isinstance(value.value, str):
                            continue
                        if not helper_used:
                            offenders.append(f"{path.name}:{node.lineno}")
        self.assertEqual(offenders, [])

    def test_broad_exception_handlers_use_only_fixed_error_text(self) -> None:
        offenders: list[str] = []
        for path, tree in self._routes():
            for handler in ast.walk(tree):
                if not isinstance(handler, ast.ExceptHandler) or handler.type is None:
                    continue
                if not _broad_exception(handler.type):
                    continue
                for node in ast.walk(handler):
                    if not isinstance(node, ast.Return) or node.value is None:
                        continue
                    for value in _error_values(node.value):
                        if not (isinstance(value, ast.Constant) and isinstance(value.value, str)):
                            offenders.append(f"{path.name}:{node.lineno}")
        self.assertEqual(offenders, [])


if __name__ == "__main__":
    unittest.main()
