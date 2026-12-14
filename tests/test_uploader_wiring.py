"""Uploader propagation from import session to paper."""

import unittest
from unittest import mock

from services.imports import session
from services.pipeline.builtin import PaperSink


class UploaderWiringTest(unittest.TestCase):
    def test_created_by_for_session(self) -> None:
        class Conn:
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def execute(self, *args, **kwargs):
                return self

            def fetchone(self):
                return ("alice",)

        with mock.patch("services.imports.session.core_connection", return_value=Conn()):
            self.assertEqual(session.created_by_for("imp1"), "alice")

    def test_paper_sink_passes_uploader(self) -> None:
        with mock.patch("services.pipeline.builtin.normalize_metadata", return_value={"metadata_errors": []}), \
             mock.patch("services.pipeline.builtin.build_paper") as build:
            PaperSink().write({}, {"paper_id": "p1", "source_kind": "pdf", "created_by": "alice"})
        self.assertEqual(build.call_args.kwargs["uploaded_by"], "alice")


if __name__ == "__main__":
    unittest.main()
