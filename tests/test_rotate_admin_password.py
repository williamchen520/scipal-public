"""LOG-15: password rotation never prints the secret to stdout."""

from __future__ import annotations

import io
import os
import stat
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from scripts import rotate_admin_password as rotate


class RotatePasswordTests(unittest.TestCase):
    def test_password_file_is_used_and_not_printed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "secret.txt"
            path.write_text("S3cret-from-file\n", encoding="utf-8")
            conn = mock.MagicMock()
            conn.execute.return_value.fetchone.return_value = {"user_id": "u1"}
            argv = ["rotate", "--username", "admin", "--password-file", str(path)]
            with mock.patch.object(sys, "argv", argv):
                with mock.patch("services.db.pg_pool.auth_connection", return_value=conn):
                    out = io.StringIO()
                    with redirect_stdout(out):
                        self.assertEqual(rotate.main(), 0)
        self.assertNotIn("S3cret-from-file", out.getvalue())
        self.assertIn("rotated user=admin", out.getvalue())

    def test_generated_password_goes_to_owner_only_file(self) -> None:
        conn = mock.MagicMock()
        conn.execute.return_value.fetchone.return_value = {"user_id": "u1"}
        with mock.patch.object(sys, "argv", ["rotate", "--quiet"]):
            with mock.patch("services.db.pg_pool.auth_connection", return_value=conn):
                with mock.patch.object(sys.stdin, "isatty", return_value=False):
                    with mock.patch.object(sys.stdin, "readline", return_value=""):
                        with mock.patch.object(rotate.secrets, "token_urlsafe", return_value="generated-secret"):
                            out = io.StringIO()
                            with redirect_stdout(out):
                                self.assertEqual(rotate.main(), 0)
        line = out.getvalue().strip()
        self.assertTrue(line.startswith("password_file="))
        path = Path(line.split("=", 1)[1])
        try:
            self.assertEqual(path.read_text(encoding="utf-8").strip(), "generated-secret")
            if os.name != "nt":
                mode = stat.S_IMODE(os.stat(path).st_mode)
                self.assertEqual(mode, 0o600)
        finally:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
