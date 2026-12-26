"""P5/route matrix: 200/400/401/403/404 on a real PG-backed app."""

from __future__ import annotations

import os
import unittest
from tests.support.env_gate import env_gated

from api_server_factory import create_app

DSN = os.environ.get("SCIPAL_CORE_DSN") or os.environ.get("SCIPAL_PG_DSN")


@env_gated(DSN, "PostgreSQL DSN not configured")
class RouteMatrixPGTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        os.environ["SCIPAL_API_TOKEN"] = "route-matrix-token"
        cls.app = create_app()
        cls.client = cls.app.test_client()
        cls.auth = {"Authorization": "Bearer route-matrix-token"}

    def test_health_200(self) -> None:
        self.assertEqual(self.client.get("/api/health").status_code, 200)

    def test_unauthenticated_401(self) -> None:
        self.assertEqual(self.client.get("/api/papers/x").status_code, 401)

    def test_missing_paper_404(self) -> None:
        self.assertEqual(self.client.get("/api/papers/does-not-exist", headers=self.auth).status_code, 404)

    def test_pdf_without_signed_url_403(self) -> None:
        self.assertEqual(self.client.get("/api/papers/x/pdf?token=bad", headers=self.auth).status_code, 403)

    def test_qa_empty_payload_400(self) -> None:
        response = self.client.post("/api/qa/ask", json={}, headers=self.auth)
        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
