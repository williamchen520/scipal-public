"""ETH-06/07: outbound identity must be SciPal, not a browser."""

import os
import unittest
from pathlib import Path
from unittest import mock

from config.contact import require_contact_email, user_agent


class ContactIdentityTest(unittest.TestCase):
    def test_user_agent_has_contact(self) -> None:
        with mock.patch.dict(os.environ, {"SCIPAL_CONTACT_EMAIL": "a@b.org"}):
            self.assertIn("SciPal", user_agent())
            self.assertIn("mailto:a@b.org", user_agent())

    def test_placeholder_rejected(self) -> None:
        with mock.patch.dict(os.environ, {"SCIPAL_CONTACT_EMAIL": "scipal@example.org"}):
            with self.assertRaises(RuntimeError):
                require_contact_email()

    def test_download_scripts_have_no_browser_ua(self) -> None:
        for name in (
            "scripts/data_collection/download_pmc_xml.py",
            "scripts/data_collection/download_protocols.py",
            "scripts/data_collection/download_pubmed_abstracts.py",
            "scripts/download_pmc.py",
        ):
            self.assertNotIn("Mozilla/5.0", Path(name).read_text(encoding="utf-8"), name)


if __name__ == "__main__":
    unittest.main()
