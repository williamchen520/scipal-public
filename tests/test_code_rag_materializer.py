"""H5.4: deterministic workspace materialization and bundle contract tests."""

from __future__ import annotations

import contextlib
import difflib
import hashlib
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from code_rag.full_file import CodeFileError
from code_rag.materializer import MaterializationError, materialize_patch_proposal
from code_rag.patch_proposal import PatchProposalError


BASE_TEXT = "def normalize(x):\n    return 1\n"
BASE_HASH = hashlib.sha256(BASE_TEXT.encode("utf-8")).hexdigest()
PATH = "bio_demo/normalize.py"
NEW_TEXT = "def normalize(x):\n    return 2\n"


def _diff(path: str, old: str, new: str) -> str:
    return "".join(
        difflib.unified_diff(
            old.splitlines(keepends=True),
            new.splitlines(keepends=True),
            fromfile="a/" + path,
            tofile="b/" + path,
            n=1,
        )
    )


def _git(root: Path, *args: str) -> str:
    return subprocess.check_output(
        ["git", "-C", str(root), *args],
        text=True,
        encoding="utf-8",
    ).strip()


class MaterializerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "pkg-src"
        self.root.mkdir()
        (self.root / "bio_demo").mkdir()
        (self.root / "tests").mkdir()
        (self.root / "bio_demo" / "__init__.py").write_text(
            "__all__ = ['workflow']\n", encoding="utf-8"
        )
        (self.root / "bio_demo" / "normalize.py").write_text(
            BASE_TEXT, encoding="utf-8"
        )
        (self.root / "bio_demo" / "cli.py").write_text(
            "def main():\n    return 0\n", encoding="utf-8"
        )
        (self.root / "tests" / "test_normalize.py").write_text(
            "def test_ok():\n    assert True\n", encoding="utf-8"
        )
        (self.root / "README.md").write_text(
            "readme bytes\n", encoding="utf-8"
        )
        (self.root / "data.bin").write_bytes(b"\x00\xff\r\n")
        (self.root / "pyproject.toml").write_text(
            "[project]\n"
            "name = 'bio-demo'\n"
            "version = '1.2.3'\n"
            "dependencies = ['scanpy>=1.9']\n"
            "\n"
            "[project.scripts]\n"
            "bio-demo = 'bio_demo.cli:main'\n",
            encoding="utf-8",
        )
        _git(self.root, "init", "-q")
        _git(self.root, "config", "user.email", "materializer@example.invalid")
        _git(self.root, "config", "user.name", "Materializer Test")
        _git(self.root, "add", ".")
        _git(self.root, "commit", "-q", "-m", "base")
        self.commit = _git(self.root, "rev-parse", "HEAD")
        self.snapshot = {
            "library_id": "lib_1",
            "snapshot_id": "snap_1",
            "commit_sha": self.commit,
            "ref": "v1.2.3",
            "package_version": "1.2.3",
            "is_active": False,
        }
        self.full_file = {
            "kind": "code_full_file",
            "library_id": "lib_1",
            "snapshot_id": "snap_1",
            "commit_sha": self.commit,
            "package_version": "1.2.3",
            "path": PATH,
            "content_hash": BASE_HASH,
            "hash_verified": True,
            "full_file": True,
            "text": BASE_TEXT,
        }

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _proposal(self, *, changes=None, base=None):
        return {
            "proposal_id": "prop_1",
            "task": "change the threshold",
            "summary": "change threshold",
            "base": base or {
                "library_id": "lib_1",
                "snapshot_id": "snap_1",
                "commit_sha": self.commit,
                "package_version": "1.2.3",
            },
            "changes": changes or [
                {
                    "op": "update",
                    "path": PATH,
                    "base_content_hash": BASE_HASH,
                    "diff": _diff(PATH, BASE_TEXT, NEW_TEXT),
                },
                {
                    "op": "add",
                    "path": "bio_demo/helper.py",
                    "content": "def helper():\n    return 3\n",
                },
            ],
        }

    @contextlib.contextmanager
    def _validation(self, *, snapshot=None, files=None):
        snapshot = snapshot or self.snapshot
        files = {PATH: self.full_file} if files is None else files

        def get_full(library_id, path, *, snapshot_id=None, dsn=None):
            if path in files:
                return files[path]
            raise CodeFileError("file_not_found", f"file not found: {path}")

        with mock.patch(
            "code_rag.patch_proposal.get_snapshot", return_value=snapshot
        ), mock.patch(
            "code_rag.patch_proposal.get_full_file", side_effect=get_full
        ):
            yield

    def _materialize(self, proposal, name: str = "workspace", **kwargs):
        workspace = Path(self.tmp.name) / name
        with self._validation():
            return materialize_patch_proposal(
                proposal,
                source_root=self.root,
                workspace_dir=workspace,
                dsn="dsn",
                **kwargs,
            )

    def _add_gitlink(self) -> None:
        _git(
            self.root, "update-index", "--add", "--cacheinfo",
            "160000", self.commit, "linked",
        )
        (self.root / "linked").mkdir()
        _git(self.root, "commit", "-q", "-m", "add linked submodule")
        self.commit = _git(self.root, "rev-parse", "HEAD")
        self.snapshot["commit_sha"] = self.commit
        self.full_file["commit_sha"] = self.commit

    def test_materializes_workspace_and_runnable_bundle(self) -> None:
        result = self._materialize(
            self._proposal(), image_digest="sha256:" + "a" * 64
        )
        workspace = Path(result["workspace_path"])
        bundle = result["bundle"]
        self.assertEqual(bundle["kind"], "runnable_script_bundle")
        self.assertEqual(bundle["schema"], "scipal.runnable_script_bundle.v1")
        self.assertTrue(bundle["runnable"])
        self.assertEqual(bundle["entrypoint"]["name"], "bio-demo")
        self.assertEqual(bundle["run_command"][:2], ["python", "-c"])
        self.assertIn("import_module('bio_demo.cli')", bundle["run_command"][2])
        self.assertIn("SystemExit(f())", bundle["run_command"][2])
        self.assertEqual(bundle["test_status"], "not_run")
        self.assertFalse(bundle["tests_executed"])
        self.assertFalse(bundle["execution_verified"])
        self.assertEqual(bundle["run_status"], "not_run")
        self.assertEqual(bundle["package"]["name"], "bio-demo")
        self.assertEqual(bundle["package"]["version"], "1.2.3")
        self.assertEqual(bundle["image_digest"], "sha256:" + "a" * 64)
        self.assertTrue(bundle["bundle_hash"].startswith("sha256:"))
        self.assertTrue(bundle["bundle_id"].startswith("bundle_"))
        self.assertIn("scanpy", [item["name"] for item in bundle["dependencies"]])
        self.assertIn("pyproject.toml", [item["path"] for item in bundle["manifests"]])
        self.assertIn("tests/test_normalize.py", bundle["tests"])
        self.assertEqual(
            (workspace / "bio_demo/normalize.py").read_text(encoding="utf-8"),
            NEW_TEXT,
        )
        self.assertEqual(
            (workspace / "bio_demo/helper.py").read_text(encoding="utf-8"),
            "def helper():\n    return 3\n",
        )
        self.assertEqual(
            (workspace / "README.md").read_bytes(),
            (self.root / "README.md").read_bytes(),
        )
        self.assertEqual(
            (workspace / "data.bin").read_bytes(),
            (self.root / "data.bin").read_bytes(),
        )
        statuses = {item["path"]: item["status"] for item in bundle["files"]}
        self.assertEqual(statuses[PATH], "updated")
        self.assertEqual(statuses["bio_demo/helper.py"], "added")
        self.assertEqual(statuses["README.md"], "unchanged")
        self.assertEqual(bundle["file_count"], len(bundle["files"]))
        self.assertEqual(bundle["provenance"]["materializer"], "h5.4")
        self.assertTrue(bundle["provenance"]["source_git_commit_verified"])

    def test_materialization_is_reproducible_across_workspace_paths(self) -> None:
        first = self._materialize(self._proposal(), name="workspace_a")
        second = self._materialize(self._proposal(), name="workspace_b")
        self.assertEqual(first["bundle"], second["bundle"])

    def test_bundle_manifest_can_be_written_outside_workspace(self) -> None:
        bundle_path = Path(self.tmp.name) / "bundle.json"
        result = self._materialize(self._proposal(), bundle_path=bundle_path)
        saved = json.loads(bundle_path.read_text(encoding="utf-8"))
        self.assertEqual(saved, result["bundle"])

    def test_bundle_path_inside_workspace_is_rejected(self) -> None:
        workspace = Path(self.tmp.name) / "bundle-workspace"
        with self._validation(), self.assertRaises(MaterializationError) as caught:
            materialize_patch_proposal(
                self._proposal(),
                source_root=self.root,
                workspace_dir=workspace,
                dsn="dsn",
                bundle_path=workspace / "bundle.json",
            )
        self.assertEqual(caught.exception.code, "bundle_path_inside_workspace")
        self.assertFalse(workspace.exists())

    def test_bundle_path_inside_source_root_is_rejected(self) -> None:
        workspace = Path(self.tmp.name) / "source-bundle-workspace"
        with self._validation(), self.assertRaises(MaterializationError) as caught:
            materialize_patch_proposal(
                self._proposal(),
                source_root=self.root,
                workspace_dir=workspace,
                dsn="dsn",
                bundle_path=self.root / "bundle.json",
            )
        self.assertEqual(caught.exception.code, "bundle_path_inside_source_root")
        self.assertFalse(workspace.exists())

    def test_bad_patch_does_not_create_workspace(self) -> None:
        proposal = self._proposal(changes=[{
            "op": "update",
            "path": PATH,
            "base_content_hash": "0" * 64,
            "diff": _diff(PATH, BASE_TEXT, NEW_TEXT),
        }])
        workspace = Path(self.tmp.name) / "bad-workspace"
        with self._validation():
            with self.assertRaises(PatchProposalError):
                materialize_patch_proposal(
                    proposal,
                    source_root=self.root,
                    workspace_dir=workspace,
                    dsn="dsn",
                )
        self.assertFalse(workspace.exists())

    def test_source_root_base_mismatch_is_rejected(self) -> None:
        (self.root / PATH).write_text("tampered\n", encoding="utf-8")
        workspace = Path(self.tmp.name) / "bad-base"
        with self._validation():
            with self.assertRaises(MaterializationError) as caught:
                materialize_patch_proposal(
                    self._proposal(),
                    source_root=self.root,
                    workspace_dir=workspace,
                    dsn="dsn",
                )
        self.assertEqual(caught.exception.code, "source_root_base_mismatch")
        self.assertFalse(workspace.exists())

    def test_source_root_commit_mismatch_is_rejected(self) -> None:
        wrong = "0" * 40
        snapshot = {**self.snapshot, "commit_sha": wrong}
        proposal = self._proposal(base={
            "library_id": "lib_1",
            "snapshot_id": "snap_1",
            "commit_sha": wrong,
            "package_version": "1.2.3",
        })
        workspace = Path(self.tmp.name) / "bad-commit"
        with self._validation(snapshot=snapshot):
            with self.assertRaises(MaterializationError) as caught:
                materialize_patch_proposal(
                    proposal,
                    source_root=self.root,
                    workspace_dir=workspace,
                    dsn="dsn",
                )
        self.assertEqual(caught.exception.code, "source_root_commit_mismatch")
        self.assertFalse(workspace.exists())

    def test_dirty_source_root_is_rejected(self) -> None:
        (self.root / "README.md").write_text("uncommitted\n", encoding="utf-8")
        workspace = Path(self.tmp.name) / "dirty-source"
        with self._validation(), self.assertRaises(MaterializationError) as caught:
            materialize_patch_proposal(
                self._proposal(),
                source_root=self.root,
                workspace_dir=workspace,
                dsn="dsn",
            )
        self.assertEqual(caught.exception.code, "source_root_dirty")
        self.assertFalse(workspace.exists())

    def test_non_utf8_base_file_is_rejected(self) -> None:
        (self.root / PATH).write_bytes(b"def normalize(x):\n    return 1\n\xff")
        workspace = Path(self.tmp.name) / "non-utf8-base"
        with self._validation(), self.assertRaises(MaterializationError) as caught:
            materialize_patch_proposal(
                self._proposal(),
                source_root=self.root,
                workspace_dir=workspace,
                dsn="dsn",
            )
        self.assertEqual(caught.exception.code, "source_root_base_unreadable")
        self.assertFalse(workspace.exists())

    def test_non_git_source_can_materialize_with_verified_base_hash(self) -> None:
        plain = Path(self.tmp.name) / "plain-src"
        shutil.copytree(
            self.root, plain, ignore=shutil.ignore_patterns(".git")
        )
        workspace = Path(self.tmp.name) / "plain-workspace"
        with self._validation():
            result = materialize_patch_proposal(
                self._proposal(),
                source_root=plain,
                workspace_dir=workspace,
                dsn="dsn",
            )
        self.assertTrue((workspace / PATH).is_file())
        self.assertFalse(result["bundle"]["provenance"]["source_git_commit_verified"])
        self.assertTrue(result["bundle"]["provenance"]["source_base_hash_verified"])
        self.assertFalse(result["bundle"]["tests_executed"])

    def test_unexpanded_gitlink_is_skipped_and_recorded(self) -> None:
        self._add_gitlink()
        result = self._materialize(self._proposal(), name="gitlink-workspace")
        bundle = result["bundle"]
        self.assertEqual(
            bundle["provenance"]["skipped_gitlinks"], ["linked"]
        )
        self.assertNotIn(
            "linked", [item["path"] for item in bundle["files"]]
        )

    def test_change_under_unexpanded_gitlink_is_rejected(self) -> None:
        self._add_gitlink()
        proposal = self._proposal(changes=[{
            "op": "add",
            "path": "linked/new_module.py",
            "content": "value = 1\n",
        }])
        workspace = Path(self.tmp.name) / "gitlink-target"
        with self._validation(), self.assertRaises(MaterializationError) as caught:
            materialize_patch_proposal(
                proposal,
                source_root=self.root,
                workspace_dir=workspace,
                dsn="dsn",
            )
        self.assertEqual(caught.exception.code, "source_root_gitlink_path")
        self.assertFalse(workspace.exists())

    def test_add_only_non_git_source_is_rejected(self) -> None:
        plain = Path(self.tmp.name) / "plain-add-src"
        shutil.copytree(
            self.root, plain, ignore=shutil.ignore_patterns(".git")
        )
        proposal = self._proposal(changes=[{
            "op": "add",
            "path": "bio_demo/helper.py",
            "content": "def helper():\n    return 3\n",
        }])
        workspace = Path(self.tmp.name) / "plain-add-workspace"
        with self._validation(), self.assertRaises(MaterializationError) as caught:
            materialize_patch_proposal(
                proposal,
                source_root=plain,
                workspace_dir=workspace,
                dsn="dsn",
            )
        self.assertEqual(caught.exception.code, "source_root_unverified")
        self.assertFalse(workspace.exists())

    def test_add_cannot_overwrite_a_source_file_missing_from_code_db(self) -> None:
        proposal = self._proposal(changes=[{
            "op": "add",
            "path": "README.md",
            "content": "replacement\n",
        }])
        workspace = Path(self.tmp.name) / "add-collision"
        with self._validation():
            with self.assertRaises(MaterializationError) as caught:
                materialize_patch_proposal(
                    proposal,
                    source_root=self.root,
                    workspace_dir=workspace,
                    dsn="dsn",
                )
        self.assertEqual(caught.exception.code, "add_target_exists")
        self.assertFalse(workspace.exists())

    def test_existing_workspace_is_rejected(self) -> None:
        workspace = Path(self.tmp.name) / "existing"
        workspace.mkdir()
        with self._validation():
            with self.assertRaises(MaterializationError) as caught:
                materialize_patch_proposal(
                    self._proposal(),
                    source_root=self.root,
                    workspace_dir=workspace,
                    dsn="dsn",
                )
        self.assertEqual(caught.exception.code, "workspace_exists")


if __name__ == "__main__":
    unittest.main()
