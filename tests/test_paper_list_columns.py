"""Paper list projection must expose license/owner/retraction."""

import unittest

from services.db.read_router import PAPER_COLUMNS


class PaperListColumnsTest(unittest.TestCase):
    def test_contract_fields(self) -> None:
        for column in ("license", "uploaded_by", "retracted"):
            self.assertIn(column, PAPER_COLUMNS)


if __name__ == "__main__":
    unittest.main()
