import unittest

from services.proposals.review import _hash, _item_hash, review_batch


class ProposalBatchReviewTest(unittest.TestCase):
    def test_item_hash_is_stable(self):
        self.assertEqual(_item_hash("approve", "p1"), _item_hash("approve", "p1"))

    def test_invalid_action_rejected_before_db(self):
        with self.assertRaises(ValueError):
            review_batch(batch_op_id="01J8Z6Y3V6Q4W5X7Y8Z9A0B1C2", action="delete", items=[{"proposal_id": "p"}])

    def test_duplicate_items_rejected_before_db(self):
        with self.assertRaises(ValueError):
            review_batch(batch_op_id="01J8Z6Y3V6Q4W5X7Y8Z9A0B1C2", action="reject",
                         items=[{"proposal_id": "p", "reason": "x"}, {"proposal_id": "p", "reason": "y"}])

    def test_batch_hash_is_order_independent(self):
        a = {"action": "reject", "items": [{"proposal_id": "p1"}, {"proposal_id": "p2"}]}
        b = {"action": "reject", "items": [{"proposal_id": "p2"}, {"proposal_id": "p1"}]}
        self.assertEqual(_hash(a), _hash(b))


if __name__ == "__main__":
    unittest.main()
