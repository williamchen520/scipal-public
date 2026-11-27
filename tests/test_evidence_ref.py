import unittest

from services.evidence.ref import EvidenceRef, from_claim_rows
from services.proposals.drafts import validate_evidence_tree


class EvidenceRefTest(unittest.TestCase):
    def test_tree_round_trip(self):
        tree = {
            "source_kind": "literature", "document_id": "paper1", "node_id": "s1",
            "quote": "quoted sentence", "anchor": {"char_start": 1, "char_end": 5},
            "section_path": ["Results", "Outcome"],
        }
        ref = EvidenceRef.from_tree(tree)
        restored = EvidenceRef.from_tree(ref.to_tree())
        self.assertEqual(ref, restored)
        self.assertEqual(restored.section_path, ("Results", "Outcome"))

    def test_claim_row_adapter_preserves_relation(self):
        ref = EvidenceRef.from_claim_row({
            "source_type": "literature", "paper_id": "p1", "node_id": "s1",
            "quote": "q", "relation": "supports", "strength": "0.8",
        })
        self.assertEqual(ref.relation, "supports")
        self.assertEqual(ref.strength, 0.8)

    def test_invalid_anchor_rejected(self):
        with self.assertRaises(ValueError):
            EvidenceRef.from_tree({
                "source_kind": "literature", "document_id": "p1", "anchor": {},
            })

    def test_validate_evidence_tree_uses_ref(self):
        tree = {
            "source_kind": "code", "document_id": "repo/a.py",
            "anchor": {"file_path": "a.py", "line_start": 1, "line_end": 3},
        }
        self.assertIs(validate_evidence_tree(tree), tree)


if __name__ == "__main__":
    unittest.main()
