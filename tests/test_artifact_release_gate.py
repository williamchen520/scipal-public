import unittest
from unittest.mock import patch

from flask import Flask

from routes.artifacts import _release_required


class ArtifactReleaseGateTest(unittest.TestCase):
    def test_release_required_blocks_unreleased_artifact(self):
        app = Flask(__name__)
        with app.app_context(), patch(
            "services.artifacts.release.release_status",
            return_value={"released": False, "release": None},
        ):
            response, code = _release_required("art_test")
        self.assertEqual(code, 409)
        self.assertIn("release approval", response.get_json()["error"])

    def test_release_required_allows_released_artifact(self):
        app = Flask(__name__)
        with app.app_context(), patch(
            "services.artifacts.release.release_status",
            return_value={"released": True, "release": {"release_id": "rel_test"}},
        ):
            self.assertIsNone(_release_required("art_test"))


if __name__ == "__main__":
    unittest.main()
