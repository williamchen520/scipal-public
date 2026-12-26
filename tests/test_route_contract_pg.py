"""P4: real-PG route contract smoke tests (401/403/404/400 where stable)."""

from __future__ import annotations

import os
import unittest
from tests.support.env_gate import env_gated

from api_server_factory import create_app

DSN = os.environ.get("SCIPAL_CORE_DSN") or os.environ.get("SCIPAL_PG_DSN")


@env_gated(DSN, "PostgreSQL DSN not configured")
class RouteContractPGTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        os.environ["SCIPAL_AUTH_REQUIRED"] = "0"
        cls.app = create_app()
        cls.client = cls.app.test_client()

    def test_health_200(self) -> None:
        self.assertEqual(self.client.get("/api/health").status_code, 200)

    def test_missing_paper_requires_auth_401(self) -> None:
        self.assertEqual(self.client.get("/api/papers/does-not-exist").status_code, 401)

    def test_pdf_requires_auth_401(self) -> None:
        self.assertEqual(self.client.get("/api/papers/x/pdf").status_code, 401)

    def test_qa_empty_payload_400(self) -> None:
        response = self.client.post("/api/qa/ask", json={})
        self.assertIn(response.status_code, (400, 401, 422))


if __name__ == "__main__":
    unittest.main()
