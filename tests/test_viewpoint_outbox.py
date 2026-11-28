import unittest

from services.proposals.viewpoint_outbox import next_status


class ViewpointOutboxPolicyTest(unittest.TestCase):
    def test_retry_until_max(self):
        self.assertEqual(next_status(0, 3), "queued")
        self.assertEqual(next_status(2, 3), "queued")
        self.assertEqual(next_status(3, 3), "dead")


if __name__ == "__main__":
    unittest.main()
