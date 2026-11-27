import unittest

from scripts.contract_duplicate_guard import collisions, fingerprint


class ContractDuplicateGuardTest(unittest.TestCase):
    def test_same_contract_collides(self):
        contract = {"inputs": ["a"], "outputs": ["b"], "side_effects": [], "invariants": []}
        manifest = {"capabilities": [
            {"id": "a", "status": "active", "contract": contract},
            {"id": "b", "status": "active", "contract": contract},
        ]}
        found = collisions(manifest)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["capabilities"], ["a", "b"])

    def test_deprecated_is_ignored(self):
        contract = {"inputs": ["a"]}
        manifest = {"capabilities": [
            {"id": "a", "status": "active", "contract": contract},
            {"id": "b", "status": "deprecated", "contract": contract},
        ]}
        self.assertEqual(collisions(manifest), [])

    def test_fingerprint_is_stable(self):
        self.assertEqual(fingerprint({"a": 1, "b": 2}), fingerprint({"b": 2, "a": 1}))


if __name__ == "__main__":
    unittest.main()
