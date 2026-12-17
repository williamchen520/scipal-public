"""P0.2 env template checks."""

from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path

from scripts.config_template import check_template, parse_template, write_env


class ConfigTemplateTest(unittest.TestCase):
    def test_template_is_valid_and_has_no_real_secret(self):
        self.assertEqual(check_template(), [])
        values = parse_template()
        for key in ("SCIPAL_SECRET_KEY", "SCIPAL_URL_SECRET", "SCIPAL_PSEUDONYM_KEY"):
            self.assertIn(key, values)
            self.assertTrue(
                values[key] == "" or values[key].startswith(("replace-with", "sk-your", "your-"))
            )

    def test_new_machine_env_generates_secrets(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / ".env"
            write_env(output)
            values = parse_template(output)
        for key in ("SCIPAL_SECRET_KEY", "SCIPAL_URL_SECRET", "SCIPAL_PSEUDONYM_KEY"):
            self.assertRegex(values[key], re.compile(r"^[0-9a-f]{64}$"))

    def test_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / ".env"
            output.write_text("existing\n", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                write_env(output)
