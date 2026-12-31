"""P1: partial-edit goldens over the real limma Bioconductor R source subset."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from code_rag.full_file import CodeFileError
from code_rag.materializer import materialize_patch_proposal
from code_rag.patch_proposal import apply_unified_diff, validate_patch_proposal
from scripts.code_sandbox import image_id
from services.harness.adapters import MaterializationAdapter
from services.harness.contracts import TrialSpec
from services.harness.materialization import materialization_assertions
from services.harness.runner import TrialRunner
from services.harness.service import TrialService
from tests.support.env_gate import env_gated
from tests.test_harness_materialization import _Store

ROOT = Path(__file__).resolve().parent.parent
FIXTURE_ROOT = ROOT / "tests" / "fixtures" / "code_materialization"
MANIFEST_PATH = FIXTURE_ROOT / "limma_r_bioconductor_goldens.json"

_R_GOLDENS_INTEGRATION = (
    os.environ.get("SCIPAL_R_BIO_GOLDENS") == "1" and bool(shutil.which("docker"))
)


class RBioconductorPartialEditGoldenStructureTests(unittest.TestCase):
    def setUp(self) -> None:
        self.manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        self.snapshot = ROOT / self.manifest["source_snapshot"]["dist_snapshot"]

    def test_manifest_has_three_review_categories(self) -> None:
        self.assertEqual(
            self.manifest["schema"], "scipal.r_bioconductor_partial_edit_goldens.v1"
        )
        self.assertEqual(self.manifest["contract_version"], "2026-12-28.1")
        cases = self.manifest["cases"]
        self.assertEqual(len(cases), 3)
        self.assertEqual(
            {case["category"] for case in cases},
            {"threshold", "parameter_passing", "function_fix"},
        )
        self.assertEqual(len({case["id"] for case in cases}), 3)
        source = self.manifest["source_snapshot"]
        self.assertEqual(source["distribution"], "limma")
        self.assertEqual(source["version"], "4.1.5")
        origin = json.loads(
            (self.snapshot / "SOURCE.json").read_text(encoding="utf-8")
        )
        self.assertEqual(origin["distribution"], "limma")
        self.assertEqual(origin["version"], "4.1.5")
        self.assertEqual(
            origin["source_commit"], source["source_commit"]
        )

    def test_snapshot_tree_matches_recorded_hashes(self) -> None:
        source = self.manifest["source_snapshot"]
        actual = []
        for path in sorted(item for item in self.snapshot.rglob("*") if item.is_file()):
            actual.append({
                "path": path.relative_to(self.snapshot).as_posix(),
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "size": path.stat().st_size,
            })
        self.assertEqual(actual, source["files"])
        self.assertEqual(len(actual), source["file_count"])
        canonical = json.dumps(
            [[item["path"], item["sha256"]] for item in actual],
            ensure_ascii=False,
            separators=(",", ":"),
        )
        self.assertEqual(
            source["tree_sha256"],
            "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
        )

    def test_each_golden_is_a_small_diff_on_recorded_base(self) -> None:
        for case in self.manifest["cases"]:
            with self.subTest(case=case["id"]):
                target = self.snapshot / case["target_path"]
                base_text = target.read_text(encoding="utf-8")
                self.assertEqual(
                    hashlib.sha256(base_text.encode("utf-8")).hexdigest(),
                    case["base_sha256"],
                )
                new_text, stats = apply_unified_diff(
                    base_text, case["diff"], case["target_path"]
                )
                expected = case["expected"]
                self.assertEqual(
                    hashlib.sha256(new_text.encode("utf-8")).hexdigest(),
                    expected["new_sha256"],
                )
                self.assertEqual(stats["hunks"], expected["hunks"])
                self.assertEqual(stats["lines_added"], expected["lines_added"])
                self.assertEqual(stats["lines_removed"], expected["lines_removed"])
                self.assertLessEqual(
                    stats["lines_added"] + stats["lines_removed"],
                    case["max_changed_lines"],
                )
                self.assertLess(
                    stats["lines_added"] + stats["lines_removed"],
                    len(base_text.splitlines()),
                )
                self.assertNotEqual(new_text, base_text)

    def test_added_files_are_only_entrypoint_and_test(self) -> None:
        for case in self.manifest["cases"]:
            with self.subTest(case=case["id"]):
                added = {item["path"]: item for item in case["added_files"]}
                expected = case["expected"]
                self.assertEqual(
                    set(added),
                    {expected["entrypoint_target"], expected["test_path"]},
                )
                self.assertTrue(
                    expected["test_path"].startswith(
                        expected["test_dir"].rstrip("/") + "/"
                    )
                )
                for item in added.values():
                    content = item["content"]
                    self.assertEqual(
                        hashlib.sha256(content.encode("utf-8")).hexdigest(),
                        item["sha256"],
                    )
                    self.assertEqual(len(content.encode("utf-8")), item["size"])
                self.assertIn(
                    "source(", added[expected["entrypoint_target"]]["content"]
                )
                self.assertIn(
                    "testthat::test_that(",
                    added[expected["test_path"]]["content"],
                )
                self.assertEqual(expected["test_status"], "passed")

    def test_unchanged_file_count_excludes_only_the_edited_target(self) -> None:
        source_files = self.manifest["source_snapshot"]["files"]
        snapshot_paths = {item["path"] for item in source_files}
        for case in self.manifest["cases"]:
            with self.subTest(case=case["id"]):
                self.assertIn(case["target_path"], snapshot_paths)
                added_paths = {item["path"] for item in case["added_files"]}
                self.assertTrue(snapshot_paths.isdisjoint(added_paths))
                self.assertEqual(
                    case["expected"]["unchanged_file_count"],
                    len(source_files) - 1,
                )

    def test_r_image_is_pinned(self) -> None:
        image = self.manifest["image"]
        self.assertEqual(image["tag"], "scipal-r-goldens:r-4.5.0")
        self.assertEqual(image["r"], "4.5.0")
        self.assertEqual(image["testthat"], "3.2.3")
        self.assertRegex(image["digest"], r"^sha256:[0-9a-f]{64}$")
        self.assertRegex(image["base_digest"], r"^sha256:[0-9a-f]{64}$")
        dockerfile = ROOT / "deploy" / "Dockerfile.r-goldens"
        self.assertTrue(dockerfile.is_file())
        self.assertIn(
            "FROM scipal-app:latest",
            dockerfile.read_text(encoding="utf-8"),
        )


class RBioconductorPartialEditGoldenIntegrationTests(unittest.TestCase):
    @env_gated(
        _R_GOLDENS_INTEGRATION,
        "set SCIPAL_R_BIO_GOLDENS=1 in an environment with Docker to run R golden replay",
    )
    def test_real_materialization_sandbox_and_harness_replay(self) -> None:
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        image = manifest["image"]["tag"]
        actual_digest = image_id(image)
        self.assertEqual(
            actual_digest,
            manifest["image"]["digest"],
            "R golden image digest changed; rebuild/deploy the pinned image or update the manifest deliberately",
        )
        source_dir = ROOT / manifest["source_snapshot"]["dist_snapshot"]
        snapshot_files = {
            item["path"]: item["sha256"]
            for item in manifest["source_snapshot"]["files"]
        }
        for case in manifest["cases"]:
            with self.subTest(case=case["id"]):
                self._run_case(manifest, source_dir, snapshot_files, case)

    def _run_case(
        self,
        manifest: dict,
        source_dir: Path,
        snapshot_files: dict[str, str],
        case: dict,
    ) -> None:
        with tempfile.TemporaryDirectory(prefix="scipal-r-golden-") as tmp:
            base = Path(tmp)
            repo = base / "source"
            shutil.copytree(source_dir, repo)
            self._git(repo, "init", "-q")
            self._git(repo, "config", "user.email", "bio@example.invalid")
            self._git(repo, "config", "user.name", "R Golden")
            self._git(repo, "add", ".")
            self._git(repo, "commit", "-q", "-m", "limma R source subset")
            commit = self._git(repo, "rev-parse", "HEAD").strip()
            snapshot = {
                "library_id": "lib_bio_limma",
                "snapshot_id": "snap_bio_limma_4_1_5",
                "commit_sha": commit,
                "ref": "4.1.5",
                "package_version": "4.1.5",
                "is_active": False,
            }
            base_text = (repo / case["target_path"]).read_text(encoding="utf-8")
            full_file = {
                "kind": "code_full_file",
                "library_id": "lib_bio_limma",
                "snapshot_id": "snap_bio_limma_4_1_5",
                "commit_sha": commit,
                "package_version": "4.1.5",
                "path": case["target_path"],
                "content_hash": case["base_sha256"],
                "hash_verified": True,
                "full_file": True,
                "text": base_text,
            }

            def get_full(library_id, path, *, snapshot_id=None, dsn=None):
                if (
                    library_id == "lib_bio_limma"
                    and snapshot_id == "snap_bio_limma_4_1_5"
                    and path == case["target_path"]
                ):
                    return full_file
                raise CodeFileError("file_not_found", path)

            changes = [{
                "op": "update",
                "path": case["target_path"],
                "base_content_hash": case["base_sha256"],
                "diff": case["diff"],
            }]
            changes.extend(
                {
                    "op": "add",
                    "path": item["path"],
                    "content": item["content"],
                }
                for item in case["added_files"]
            )
            proposal = {
                "proposal_id": "r_" + case["id"],
                "task": case["title"],
                "summary": case["title"],
                "base": {
                    "library_id": "lib_bio_limma",
                    "snapshot_id": "snap_bio_limma_4_1_5",
                },
                "changes": changes,
            }
            workspace = base / "workspace"
            with mock.patch(
                "code_rag.patch_proposal.get_snapshot", return_value=snapshot
            ), mock.patch(
                "code_rag.patch_proposal.get_full_file", side_effect=get_full
            ):
                validated = validate_patch_proposal(proposal, dsn="dsn")
                change = next(
                    item for item in validated["changes"]
                    if item["op"] == "update"
                )
                expected = case["expected"]
                self.assertEqual(change["hunks"], expected["hunks"])
                self.assertEqual(change["lines_added"], expected["lines_added"])
                self.assertEqual(change["lines_removed"], expected["lines_removed"])
                self.assertEqual(
                    change["new_content_hash"], expected["new_sha256"]
                )
                materialized = materialize_patch_proposal(
                    proposal,
                    source_root=repo,
                    workspace_dir=workspace,
                    dsn="dsn",
                    entrypoint=expected["entrypoint_target"],
                    tests=[expected["test_dir"]],
                    image=manifest["image"]["tag"],
                )

            bundle = materialized["bundle"]
            rows = {row["path"]: row for row in bundle["files"]}
            self.assertEqual(bundle["tests"], [expected["test_dir"]])
            self.assertEqual(
                bundle["provenance"]["source_git_commit_verified"], True
            )
            self.assertTrue(bundle["provenance"]["source_base_hash_verified"])
            for path, digest in snapshot_files.items():
                if path == case["target_path"]:
                    self.assertEqual(rows[path]["status"], "updated")
                    self.assertEqual(rows[path]["sha256"], expected["new_sha256"])
                else:
                    self.assertEqual(rows[path]["status"], "unchanged")
                    self.assertEqual(rows[path]["sha256"], digest)
            for item in case["added_files"]:
                self.assertEqual(rows[item["path"]]["status"], "added")
                self.assertEqual(rows[item["path"]]["sha256"], item["sha256"])
            self.assertEqual(
                bundle["unchanged_file_count"],
                expected["unchanged_file_count"],
            )
            self.assertEqual(
                set(rows),
                set(snapshot_files)
                | {item["path"] for item in case["added_files"]},
            )

            fixture = base / "materialization.json"
            fixture.write_text(
                json.dumps({
                    "bundle": bundle,
                    "workspace_path": materialized["workspace_path"],
                }),
                encoding="utf-8",
            )
            assertions = materialization_assertions(
                files=sorted(rows),
                entrypoint=expected["entrypoint_target"],
                dependencies=[],
                artifacts=[],
                artifact_mode="exact",
                output_contains=expected["entry_marker"],
                output_not_contains="Traceback",
            )
            store = _Store()
            service = TrialService(store)
            trial = TrialSpec(
                "r_" + case["id"],
                case["title"],
                fixture_ref=str(fixture),
                assertions=assertions,
            )
            service.create_trial(trial)
            first_run = service.submit(trial.trial_id)
            runner = TrialRunner(store, MaterializationAdapter())
            first = runner.run_once(first_run.run_id)
            replay = service.replay(first.run_id)
            second = runner.run_once(replay.run_id)
            compared = service.compare(first.run_id, second.run_id)
            self.assertEqual(first.status, "completed")
            self.assertEqual(second.status, "completed")
            self.assertTrue(all(item.passed for item in first.assertions))
            self.assertTrue(all(item.passed for item in second.assertions))
            self.assertEqual(
                first.result["actual"]["entrypoint"]["stdout"].strip(),
                expected["entry_marker"],
            )
            self.assertEqual(
                first.result["actual"]["tests"]["status"], "passed"
            )
            self.assertTrue(compared["materialization"]["same"])
            self.assertTrue(compared["materialization"]["same_bundle_hash"])
            self.assertEqual(compared["materialization"]["changed_fields"], [])

    @staticmethod
    def _git(repo: Path, *args: str) -> str:
        return subprocess.check_output(
            ["git", "-C", str(repo), *args],
            text=True,
            encoding="utf-8",
        )


if __name__ == "__main__":
    unittest.main()
