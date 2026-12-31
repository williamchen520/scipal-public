"""H5.2: deterministic edit context builder."""

from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from code_rag.edit_context import build_edit_context

SOURCE = (
    "import numpy as np\n"
    "from .utils import helper\n"
    "\n"
    "\n"
    "def normalize(x):\n"
    "    return helper(x)\n"
)
DIGEST = hashlib.sha256(SOURCE.encode("utf-8")).hexdigest()


class _Result:
    def __init__(self, rows):
        self.rows = list(rows)

    def fetchall(self):
        return list(self.rows)

    def fetchone(self):
        return self.rows[0] if self.rows else None


class _Conn:
    def __init__(self, results):
        self.results = list(results)
        self.calls = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, sql, params=None):
        self.calls.append((sql, params))
        if not self.results:
            raise AssertionError("unexpected query")
        return _Result(self.results.pop(0))


FULL_FILE = {
    "kind": "code_full_file",
    "library_id": "lib_1",
    "snapshot_id": "snap_1",
    "source_id": "src_1",
    "commit_sha": "abc123",
    "ref": "v1.2.3",
    "package_version": "1.2.3",
    "is_active": True,
    "repo_url": "https://example.org/pkg",
    "license": "MIT",
    "path": "pkg/normalize.py",
    "language": "python",
    "file_id": "file_1",
    "unit_id": "unit_file",
    "unit_type": "file",
    "full_file": True,
    "content_hash": DIGEST,
    "computed_content_hash": DIGEST,
    "hash_verified": True,
    "byte_length": len(SOURCE.encode("utf-8")),
    "line_count": SOURCE.count("\n") + 1,
    "text": SOURCE,
    "requested_unit": {
        "unit_id": "unit_fn",
        "unit_type": "function",
        "symbol_name": "normalize",
        "start_line": 5,
        "end_line": 6,
    },
}

UNIT_ROWS = [
    {
        "unit_id": "unit_helper",
        "symbol_name": "helper",
        "unit_type": "function",
        "path": "pkg/normalize.py",
        "start_line": 1,
        "end_line": 2,
    },
    {
        "unit_id": "unit_fn",
        "symbol_name": "normalize",
        "unit_type": "function",
        "path": "pkg/normalize.py",
        "start_line": 5,
        "end_line": 6,
    },
]


def _ref(src_id, src_path, src_symbol, dst_id, dst_path, dst_symbol):
    return {
        "src_unit_id": src_id,
        "dst_unit_id": dst_id,
        "relation": "calls",
        "source": "resolver",
        "confidence": "high",
        "src_symbol": src_symbol,
        "src_unit_type": "function",
        "src_start": 1,
        "src_end": 2,
        "src_path": src_path,
        "dst_symbol": dst_symbol,
        "dst_unit_type": "function",
        "dst_start": 3,
        "dst_end": 4,
        "dst_path": dst_path,
    }


REF_ROWS = [
    _ref(
        "unit_caller",
        "pkg/caller.py",
        "call_normalize",
        "unit_fn",
        "pkg/normalize.py",
        "normalize",
    ),
    _ref(
        "unit_test",
        "tests/test_normalize.py",
        "test_normalize",
        "unit_fn",
        "pkg/normalize.py",
        "normalize",
    ),
    _ref(
        "unit_fn",
        "pkg/normalize.py",
        "normalize",
        "unit_helper",
        "pkg/utils.py",
        "helper",
    ),
]

TEST_ROWS = [
    {
        "unit_id": "unit_test",
        "symbol_name": "test_normalize",
        "unit_type": "function",
        "path": "tests/test_normalize.py",
        "start_line": 1,
        "end_line": 2,
        "relation": "calls",
        "source": "resolver",
        "confidence": "high",
    },
    {
        "unit_id": "unit_test_2",
        "symbol_name": "test_threshold",
        "unit_type": "function",
        "path": "tests/test_threshold.py",
        "start_line": 3,
        "end_line": 4,
        "relation": "calls",
        "source": "resolver",
        "confidence": "high",
    },
]

IMPORT_ROWS = [
    {"dst_unit_id": "unresolved:from .utils import helper", "dst_path": ""},
]


def _repo(root: Path, *, huge_requirements: bool = False) -> None:
    (root / "pkg").mkdir(parents=True, exist_ok=True)
    (root / "tests").mkdir(parents=True, exist_ok=True)
    (root / "pkg/normalize.py").write_text(SOURCE, encoding="utf-8")
    (root / "tests/test_normalize.py").write_text(
        "def test_normalize():\n    pass\n", encoding="utf-8"
    )
    (root / "pyproject.toml").write_text(
        "[project]\n"
        "name = 'bio-demo'\n"
        "version = '1.2.3'\n"
        "dependencies = ['scanpy>=1.9']\n"
        "\n"
        "[project.scripts]\n"
        "bio-demo = 'bio_demo.cli:main'\n",
        encoding="utf-8",
    )
    requirements = "scanpy>=1.9\n"
    if huge_requirements:
        requirements += "".join(f"package-{i}==1.0.0\n" for i in range(400))
    (root / "requirements.txt").write_text(requirements, encoding="utf-8")


def _build(tmp: Path, **kwargs):
    conn = _Conn(
        [UNIT_ROWS, REF_ROWS, TEST_ROWS, IMPORT_ROWS]
    )
    with mock.patch(
        "code_rag.edit_context.get_file_for_unit", return_value=FULL_FILE
    ), mock.patch(
        "code_rag.edit_context.connection", return_value=conn
    ), mock.patch(
        "code_rag.edit_context._auto_source_root", return_value=None
    ):
        result = build_edit_context(
            "lib_1",
            unit_id="unit_fn",
            source_root=str(tmp),
            dsn="dsn",
            **kwargs,
        )
    return result, conn


class EditContextTests(unittest.TestCase):
    def test_builds_full_file_and_structural_context(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            result, conn = _build(root)
        self.assertEqual(result["kind"], "code_edit_context")
        self.assertEqual(result["target_file"]["text"], SOURCE)
        self.assertEqual(result["target_file"]["content_hash"], DIGEST)
        self.assertTrue(result["target_file"]["full_file"])
        self.assertTrue(result["target_file"]["hash_verified"])
        self.assertEqual(result["target_unit"]["symbol_name"], "normalize")
        self.assertTrue(result["base"]["full_file"])
        self.assertEqual(result["base"]["content_hash"], DIGEST)
        self.assertEqual(
            result["edit_policy"]["existing_file_mode"], "minimal_diff_required"
        )
        self.assertEqual(
            result["references"]["incoming"][0]["unit_id"], "unit_caller"
        )
        self.assertEqual(
            result["references"]["outgoing"][0]["unit_id"], "unit_helper"
        )
        self.assertEqual(result["imports"], ["import numpy as np", "from .utils import helper"])
        self.assertEqual(result["tests"][0]["path"], "tests/test_normalize.py")
        self.assertEqual(result["tests"][0]["unit_id"], "unit_test")
        self.assertGreater(len(conn.calls), 3)
        self.assertIn("unit_type <> 'file'", conn.calls[0][0])

    def test_source_root_adds_profile_config_and_entrypoint(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            result, _ = _build(root)
        profile = result["package_profile"]
        self.assertTrue(profile["available"])
        self.assertEqual(profile["package_name"], "bio-demo")
        self.assertEqual(profile["version"], "1.2.3")
        self.assertTrue(profile["entrypoints"])
        self.assertEqual(result["entrypoints"][0]["name"], "bio-demo")
        self.assertEqual(
            [item["path"] for item in result["configs"]],
            ["pyproject.toml", "requirements.txt"],
        )
        self.assertIn("scanpy>=1.9", result["configs"][1]["text"])
        self.assertTrue(result["source_root"]["target_hash_verified"])
        self.assertTrue(result["source_root"]["used"])
        self.assertEqual(result["source_root"]["resolved_by"], "parameter")

    def test_auto_source_root_uses_pinned_repo_lock(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            conn = _Conn([UNIT_ROWS, REF_ROWS, TEST_ROWS, IMPORT_ROWS])
            with mock.patch(
                "code_rag.edit_context.get_file_for_unit", return_value=FULL_FILE
            ), mock.patch(
                "code_rag.edit_context.connection", return_value=conn
            ), mock.patch(
                "code_rag.edit_context._auto_source_root", return_value=root
            ):
                result = build_edit_context(
                    "lib_1", unit_id="unit_fn", dsn="dsn"
                )
        self.assertTrue(result["source_root"]["used"])
        self.assertEqual(result["source_root"]["resolved_by"], "repos.lock.json")
        self.assertTrue(result["package_profile"]["available"])

    def test_without_source_root_profile_is_explicitly_partial(self) -> None:
        conn = _Conn([UNIT_ROWS, REF_ROWS, TEST_ROWS, IMPORT_ROWS])
        with mock.patch(
            "code_rag.edit_context.get_file_for_unit", return_value=FULL_FILE
        ), mock.patch(
            "code_rag.edit_context.connection", return_value=conn
        ), mock.patch(
            "code_rag.edit_context._auto_source_root", return_value=None
        ):
            result = build_edit_context(
                "lib_1", unit_id="unit_fn", dsn="dsn"
            )
        self.assertFalse(result["package_profile"]["available"])
        self.assertEqual(result["package_profile"]["reason"], "source_root_not_available")
        self.assertEqual(result["configs"], [])
        self.assertEqual(result["entrypoints"], [])
        self.assertEqual(result["target_file"]["text"], SOURCE)

    def test_path_only_context_resolves_full_file(self) -> None:
        path_file = {key: value for key, value in FULL_FILE.items() if key != "requested_unit"}
        conn = _Conn([UNIT_ROWS, REF_ROWS, TEST_ROWS, IMPORT_ROWS])
        with mock.patch(
            "code_rag.edit_context.get_full_file", return_value=path_file
        ), mock.patch(
            "code_rag.edit_context.connection", return_value=conn
        ), mock.patch(
            "code_rag.edit_context._auto_source_root", return_value=None
        ):
            result = build_edit_context(
                "lib_1", path="pkg/normalize.py", dsn="dsn"
            )
        self.assertEqual(result["target_file"]["text"], SOURCE)
        self.assertIsNone(result["target_unit"])
        self.assertEqual(result["base"]["path"], "pkg/normalize.py")
        self.assertEqual(result["references"]["incoming"][0]["unit_id"], "unit_caller")

    def test_source_root_mismatch_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pkg").mkdir(parents=True)
            (root / "pkg/normalize.py").write_text("different\n", encoding="utf-8")
            with mock.patch(
                "code_rag.edit_context.get_file_for_unit", return_value=FULL_FILE
            ):
                with self.assertRaises(ValueError):
                    build_edit_context(
                        "lib_1",
                        unit_id="unit_fn",
                        source_root=str(root),
                        dsn="dsn",
                    )

    def test_field_caps_are_reported(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            result, _ = _build(
                root,
                max_definitions=1,
                max_relations=1,
                max_tests=1,
                max_imports=1,
            )
        self.assertEqual(len(result["definitions"]), 1)
        self.assertTrue(result["truncation"]["definitions"])
        self.assertEqual(len(result["references"]["incoming"]), 1)
        self.assertEqual(len(result["references"]["outgoing"]), 1)
        self.assertTrue(result["truncation"]["references"])
        self.assertEqual(len(result["tests"]), 1)
        self.assertTrue(result["truncation"]["tests"])
        self.assertEqual(len(result["imports"]), 1)
        self.assertTrue(result["truncation"]["imports"])

    def test_budget_trims_optional_sections_but_never_target_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root, huge_requirements=True)
            result, _ = _build(root, max_tokens=200, max_config_chars=6000)
        self.assertEqual(result["target_file"]["text"], SOURCE)
        self.assertFalse(result["truncation"]["target_file"])
        self.assertTrue(result["truncation"]["configs"])
        self.assertEqual(
            result["budget"]["within_budget"],
            result["tokens_est"] <= result["budget"]["max_tokens"],
        )
        if result["budget"]["target_file_exceeds_budget"]:
            self.assertFalse(result["budget"]["within_budget"])


if __name__ == "__main__":
    unittest.main()
