"""Outbound user-agent must not contain a BOM."""

import unittest

from config.contact import user_agent, version


class ContactTest(unittest.TestCase):
    def test_version_has_no_bom(self) -> None:
        self.assertFalse(version().startswith("\ufeff"))

    def test_user_agent_is_latin1_safe(self) -> None:
        user_agent("SciPal").encode("latin-1")


if __name__ == "__main__":
    unittest.main()
