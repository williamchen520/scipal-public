"""P1-06 regression tests: CLI option injection and Zenodo SSRF."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from code_rag import source_ingest
from code_rag.source_ingest import SourceIngestError, materialize_source


class SourceIngestOptionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)

    def test_location_starting_with_dash_rejected(self) -> None:
        with self.assertRaises(SourceIngestError):
            materialize_source(
                "github", "--upload-pack=evil", self.tmp.name,
            )
        with mock.patch.object(source_ingest.subprocess, "run") as run:
            with self.assertRaises(SourceIngestError):
                materialize_source(
                    "package", "-e", self.tmp.name,
                )
        run.assert_not_called()

    def test_option_like_ref_and_version_rejected(self) -> None:
        with self.assertRaises(SourceIngestError):
            materialize_source(
                "github", "https://github.com/org/repo", self.tmp.name, ref="-c",
            )
        with self.assertRaises(SourceIngestError):
            materialize_source(
                "package", "requests", self.tmp.name, package_version="-e",
            )

    def test_package_version_with_option_chars_rejected(self) -> None:
        for version in ("1.0; rm", "1.0 --index-url", "../evil", "-1.0"):
            with self.subTest(version=version):
                with self.assertRaises(SourceIngestError):
                    materialize_source(
                        "package", "requests", self.tmp.name, package_version=version,
                    )

    def test_invalid_github_url_rejected(self) -> None:
        with mock.patch.object(source_ingest.subprocess, "run") as run:
            with self.assertRaises(SourceIngestError):
                materialize_source("github", "file:///etc/passwd", self.tmp.name)
        run.assert_not_called()

    def test_non_github_and_insecure_github_locations_rejected(self) -> None:
        for location in (
            "https://evil.example/org/repo",
            "https://127.0.0.1/org/repo",
            "http://github.com/org/repo",
            "git@github.com:org/repo.git",
        ):
            with self.subTest(location=location):
                with mock.patch.object(source_ingest.subprocess, "run") as run:
                    with self.assertRaises(SourceIngestError):
                        materialize_source("github", location, self.tmp.name)
                run.assert_not_called()

    def test_private_github_resolution_rejected_before_clone(self) -> None:
        with mock.patch(
            "utils.safe_url.socket.getaddrinfo",
            return_value=[(2, 1, 6, "", ("127.0.0.1", 443))],
        ), mock.patch.object(source_ingest.subprocess, "run") as run:
            with self.assertRaises(SourceIngestError):
                materialize_source(
                    "github", "https://github.com/org/repo", self.tmp.name,
                )
        run.assert_not_called()

    def test_valid_github_uses_option_separator(self) -> None:
        with mock.patch.object(
            source_ingest,
            "resolve_public_target",
            return_value=("github.com", 443, "140.82.112.3"),
        ), mock.patch.object(source_ingest.subprocess, "run") as run, \
             mock.patch.object(source_ingest, "_git_commit", return_value="a" * 40):
            materialize_source(
                "github", "https://github.com/org/repo", self.tmp.name, ref="release/1.0",
            )
        command = run.call_args.args[0]
        self.assertIn("--branch=release/1.0", command)
        self.assertIn("--", command)
        self.assertLess(command.index("--"), command.index("https://github.com/org/repo"))
        env = run.call_args.kwargs["env"]
        self.assertEqual(env["GIT_TERMINAL_PROMPT"], "0")
        pairs = [
            (env[f"GIT_CONFIG_KEY_{index}"], env[f"GIT_CONFIG_VALUE_{index}"])
            for index in range(int(env["GIT_CONFIG_COUNT"]))
        ]
        self.assertIn(
            ("http.curloptResolve", "github.com:443:140.82.112.3"), pairs
        )
        self.assertIn(("http.followRedirects", "false"), pairs)

    def test_zenodo_private_host_rejected_before_download(self) -> None:
        with mock.patch(
            "utils.safe_url.socket.getaddrinfo",
            return_value=[(2, 1, 6, "", ("127.0.0.1", 443))],
        ), mock.patch("utils.safe_url.socket.create_connection") as connect:
            with self.assertRaises(SourceIngestError):
                materialize_source(
                    "zenodo", "https://zenodo.org/api/records/1/files/x.zip", self.tmp.name,
                )
        connect.assert_not_called()


if __name__ == "__main__":
    unittest.main()
