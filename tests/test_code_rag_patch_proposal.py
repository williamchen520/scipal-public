"""H5.3: minimal patch proposal validation tests."""

from __future__ import annotations

import hashlib
import unittest
from unittest import mock

from code_rag.full_file import CodeFileError
from code_rag.patch_proposal import (
    PatchProposalError,
    apply_unified_diff,
    validate_patch_proposal,
)


BASE_TEXT = "def normalize(x):\n    return 1\n"
BASE_HASH = hashlib.sha256(BASE_TEXT.encode("utf-8")).hexdigest()
PATH = "pkg/normalize.py"
UPDATE_DIFF = (
    "--- a/pkg/normalize.py\n"
    "+++ b/pkg/normalize.py\n"
    "@@ -1,2 +1,2 @@\n"
    " def normalize(x):\n"
    "-    return 1\n"
    "+    return 2\n"
)
NEW_TEXT = "def normalize(x):\n    return 2\n"
NEW_HASH = hashlib.sha256(NEW_TEXT.encode("utf-8")).hexdigest()

SNAPSHOT = {
    "library_id": "lib_1",
    "snapshot_id": "snap_1",
    "commit_sha": "abc123",
    "ref": "v1.0",
    "package_version": "1.0.0",
    "is_active": False,
}

FULL_FILE = {
    "kind": "code_full_file",
    "library_id": "lib_1",
    "snapshot_id": "snap_1",
    "commit_sha": "abc123",
    "package_version": "1.0.0",
    "path": PATH,
    "content_hash": BASE_HASH,
    "hash_verified": True,
    "full_file": True,
    "text": BASE_TEXT,
}


def _base(**overrides):
    value = {
        "library_id": "lib_1",
        "snapshot_id": "snap_1",
        "commit_sha": "abc123",
        "package_version": "1.0.0",
    }
    value.update(overrides)
    return value


def _proposal(changes, **overrides):
    value = {
        "proposal_id": "prop_1",
        "task": "change the threshold",
        "summary": "change threshold",
        "base": _base(),
        "changes": changes,
    }
    value.update(overrides)
    return value


def _update(**overrides):
    value = {
        "op": "update",
        "path": PATH,
        "base_content_hash": BASE_HASH,
        "diff": UPDATE_DIFF,
    }
    value.update(overrides)
    return value


class PatchProposalValidationTests(unittest.TestCase):
    def _validate(self, proposal, files=None):
        files = {PATH: FULL_FILE} if files is None else files

        def get_full(library_id, path, *, snapshot_id=None, dsn=None):
            if path in files:
                return files[path]
            raise CodeFileError("file_not_found", f"file not found: {path}")

        with mock.patch(
            "code_rag.patch_proposal.get_snapshot", return_value=SNAPSHOT
        ), mock.patch(
            "code_rag.patch_proposal.get_full_file", side_effect=get_full
        ):
            return validate_patch_proposal(proposal, dsn="dsn")

    def test_valid_update_patch_is_hash_verified(self) -> None:
        result = self._validate(_proposal([_update()]))
        self.assertEqual(result["status"], "proposed")
        self.assertFalse(result["applied"])
        self.assertFalse(result["workspace_written"])
        self.assertFalse(result["sandbox_started"])
        self.assertEqual(result["base"]["snapshot_id"], "snap_1")
        self.assertTrue(result["base"]["files"][0]["content_hash_verified"])
        change = result["changes"][0]
        self.assertEqual(change["op"], "update")
        self.assertEqual(change["base_content_hash"], BASE_HASH)
        self.assertEqual(change["new_content_hash"], NEW_HASH)
        self.assertEqual(change["hunks"], 1)
        self.assertEqual(change["lines_added"], 1)
        self.assertEqual(change["lines_removed"], 1)
        self.assertTrue(result["patch_hash"].startswith("sha256:"))

    def test_stale_base_hash_is_rejected(self) -> None:
        with self.assertRaises(PatchProposalError) as caught:
            self._validate(_proposal([_update(base_content_hash="0" * 64)]))
        self.assertEqual(caught.exception.code, "base_content_hash_mismatch")

    def test_stale_hunk_is_rejected(self) -> None:
        diff = UPDATE_DIFF.replace(" def normalize(x):", " def stale(x):")
        with self.assertRaises(PatchProposalError) as caught:
            self._validate(_proposal([_update(diff=diff)]))
        self.assertEqual(caught.exception.code, "hunk_mismatch")

    def test_existing_file_full_content_is_rejected(self) -> None:
        change = _update()
        change.pop("diff")
        change["content"] = NEW_TEXT
        with self.assertRaises(PatchProposalError) as caught:
            self._validate(_proposal([change]))
        self.assertEqual(
            caught.exception.code, "existing_file_full_content_forbidden"
        )

    def test_new_file_allows_full_content(self) -> None:
        content = "def new_helper():\n    return 3\n"
        result = self._validate(_proposal([{
            "op": "add",
            "path": "pkg/new_helper.py",
            "content": content,
        }]))
        change = result["changes"][0]
        self.assertEqual(change["op"], "add")
        self.assertEqual(change["content"], content)
        self.assertEqual(
            change["content_hash"],
            hashlib.sha256(content.encode("utf-8")).hexdigest(),
        )
        self.assertEqual(result["base"]["files"], [])

    def test_new_file_cannot_overwrite_existing_path(self) -> None:
        with self.assertRaises(PatchProposalError) as caught:
            self._validate(_proposal([{
                "op": "add",
                "path": PATH,
                "content": NEW_TEXT,
            }]))
        self.assertEqual(caught.exception.code, "file_already_exists")

    def test_path_traversal_is_rejected(self) -> None:
        with self.assertRaises(PatchProposalError) as caught:
            self._validate(_proposal([{
                "op": "add",
                "path": "../evil.py",
                "content": "x = 1\n",
            }]))
        self.assertEqual(caught.exception.code, "invalid_path")

    def test_diff_path_must_match_change_path(self) -> None:
        diff = UPDATE_DIFF.replace("pkg/normalize.py", "pkg/other.py")
        with self.assertRaises(PatchProposalError) as caught:
            self._validate(_proposal([_update(diff=diff)]))
        self.assertEqual(caught.exception.code, "diff_path_mismatch")

    def test_hunk_count_mismatch_is_rejected(self) -> None:
        diff = UPDATE_DIFF.replace("@@ -1,2 +1,2 @@", "@@ -1,3 +1,2 @@")
        with self.assertRaises(PatchProposalError) as caught:
            self._validate(_proposal([_update(diff=diff)]))
        self.assertEqual(caught.exception.code, "hunk_count_mismatch")

    def test_new_file_diff_is_rejected(self) -> None:
        with self.assertRaises(PatchProposalError) as caught:
            self._validate(_proposal([{
                "op": "add",
                "path": "pkg/new_helper.py",
                "diff": UPDATE_DIFF,
            }]))
        self.assertEqual(caught.exception.code, "new_file_diff_forbidden")

    def test_empty_changes_are_rejected(self) -> None:
        with self.assertRaises(PatchProposalError) as caught:
            self._validate(_proposal([]))
        self.assertEqual(caught.exception.code, "changes_required")

    def test_base_snapshot_mismatch_is_rejected(self) -> None:
        with self.assertRaises(PatchProposalError) as caught:
            self._validate(_proposal([_update()], base=_base(commit_sha="other")))
        self.assertEqual(caught.exception.code, "base_snapshot_mismatch")

    def test_patch_hash_is_repeatable(self) -> None:
        first = self._validate(_proposal([_update()]))
        second = self._validate(_proposal([_update()]))
        self.assertEqual(first["patch_hash"], second["patch_hash"])


class UnifiedDiffApplyTests(unittest.TestCase):
    def test_delete_hunk_at_start(self) -> None:
        text, stats = apply_unified_diff(
            "a\nb\nc\n",
            "--- a/a.txt\n+++ b/a.txt\n@@ -1,2 +0,0 @@\n-a\n-b\n",
            "a.txt",
        )
        self.assertEqual(text, "c\n")
        self.assertEqual(stats, {"hunks": 1, "lines_added": 0, "lines_removed": 2})

    def test_noop_diff_is_rejected(self) -> None:
        with self.assertRaises(PatchProposalError) as caught:
            apply_unified_diff(
                "a\n",
                "--- a/a.txt\n+++ b/a.txt\n@@ -1,1 +1,1 @@\n a\n",
                "a.txt",
            )
        self.assertEqual(caught.exception.code, "diff_no_changes")


if __name__ == "__main__":
    unittest.main()
