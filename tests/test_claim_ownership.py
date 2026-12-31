"""Claim object ownership (W1 1B)."""
from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask

from routes.claims import build_claims_blueprint
from services.security.principal import Principal, set_current


class FakeService:
    def ensure_schema(self, db_path):
        return None

    def get_claim(self, conn, claim_id):
        return {"claim_id": claim_id, "workspace_id": "ws2", "owner_id": "bob"}


class ClaimOwnershipTest(unittest.TestCase):
    def test_other_workspace_is_404(self):
        app = Flask(__name__)
        app.register_blueprint(
            build_claims_blueprint(db_path="unused", service=FakeService())
        )

        @app.before_request
        def _principal():
            set_current(Principal(user_id="alice", workspace_id="ws1", owner="alice"))

        client = app.test_client()
        self.assertEqual(client.get("/api/claims/c1").status_code, 404)


class FakeEvidenceService:
    class _Conn:
        def close(self):
            return None

    def ensure_schema(self, db_path):
        return None

    def connect(self, db_path):
        return self._Conn()

    def get_claim(self, conn, claim_id):
        return {
            "claim_id": claim_id,
            "workspace_id": "ws1",
            "owner_id": "alice",
            "evidence": [],
        }


class ClaimEvidenceAuditRouteTest(unittest.TestCase):
    def test_evidence_audit_returns_projection(self):
        app = Flask(__name__)
        app.register_blueprint(
            build_claims_blueprint(db_path="unused", service=FakeEvidenceService())
        )

        @app.before_request
        def _principal():
            set_current(Principal(user_id="alice", workspace_id="ws1", owner="alice"))

        with mock.patch(
            "services.projections.claim_evidence.evidence_audit",
            return_value={"ok": True, "claim_id": "c1"},
        ):
            response = app.test_client().get("/api/claims/c1/evidence-audit")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["claim_id"], "c1")


class _WriteConn:
    def close(self):
        return None


class FakeWriteService:
    def __init__(self, workspace_id="ws1", owner_id="alice"):
        self.claim = {
            "claim_id": "c1",
            "workspace_id": workspace_id,
            "owner_id": owner_id,
            "evidence": [],
        }
        self.calls = []

    def ensure_schema(self, db_path):
        return None

    def connect(self, db_path):
        return _WriteConn()

    def get_claim(self, conn, claim_id):
        return self.claim

    def decide(self, conn, claim_id, decision, **kwargs):
        self.calls.append(("decide", claim_id, decision, kwargs))
        return {"claim_id": claim_id, "decision": decision}

    def add_evidence(self, conn, claim_id, sentence_id, relation, **kwargs):
        self.calls.append(("evidence", claim_id, sentence_id, relation, kwargs))
        return {"claim_id": claim_id, "sentence_id": sentence_id}

    def search_candidates(self, conn, claim_id, direction):
        self.calls.append(("search", claim_id, direction))
        return [{"sentence_id": "s1"}]

    def interrogate(self, conn, claim_id, **kwargs):
        self.calls.append(("interrogate", claim_id, kwargs))
        return [{"sentence_id": "s1"}]

    def add_note(self, conn, claim_id, text):
        self.calls.append(("note", claim_id, text))
        return {"claim_id": claim_id, "note": text}


class ClaimWriteRouteTests(unittest.TestCase):
    def _client(self, service, workspace_id="ws1", owner_id="alice"):
        app = Flask(__name__)
        app.register_blueprint(
            build_claims_blueprint(db_path="unused", service=service)
        )

        @app.before_request
        def _principal():
            set_current(
                Principal(user_id=owner_id, workspace_id=workspace_id, owner=owner_id)
            )

        return app.test_client()

    def test_decision_validates_and_delegates(self):
        service = FakeWriteService()
        client = self._client(service)
        self.assertEqual(
            client.post("/api/claims/c1/decision", json={"decision": "maybe"}).status_code,
            400,
        )
        self.assertEqual(service.calls, [])
        response = client.post(
            "/api/claims/c1/decision", json={"decision": "accept", "note": "ok"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(service.calls[0][2], "accept")

    def test_evidence_requires_sentence_and_returns_201(self):
        service = FakeWriteService()
        client = self._client(service)
        self.assertEqual(
            client.post("/api/claims/c1/evidence", json={}).status_code, 400
        )
        response = client.post(
            "/api/claims/c1/evidence",
            json={"sentence_id": "s1", "relation": "opposes"},
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(service.calls[0][2:4], ("s1", "opposes"))

    def test_search_and_interrogate_validate_direction(self):
        service = FakeWriteService()
        client = self._client(service)
        self.assertEqual(
            client.post("/api/claims/c1/search", json={"direction": "sideways"}).status_code,
            400,
        )
        search = client.post("/api/claims/c1/search", json={"direction": "support"})
        self.assertEqual(search.status_code, 200)
        self.assertEqual(search.get_json()["candidates"][0]["sentence_id"], "s1")
        self.assertEqual(
            client.post(
                "/api/claims/c1/interrogate", json={"direction": "sideways"}
            ).status_code,
            400,
        )
        interrogate = client.post(
            "/api/claims/c1/interrogate", json={"direction": "oppose", "limit": 99}
        )
        self.assertEqual(interrogate.status_code, 200)
        self.assertEqual(service.calls[-1][2]["limit"], 8)

    def test_note_requires_text_and_returns_200(self):
        service = FakeWriteService()
        client = self._client(service)
        self.assertEqual(client.post("/api/claims/c1/note", json={}).status_code, 400)
        response = client.post("/api/claims/c1/note", json={"note": "hello"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["note"], "hello")

    def test_set_disposition_returns_201(self):
        service = FakeWriteService()
        client = self._client(service)
        with mock.patch(
            "services.claims.disposition.set_disposition",
            return_value={"choice": "A"},
        ) as dispose:
            response = client.post(
                "/api/claims/c1/disposition", json={"choice": "a", "note": "keep"}
            )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.get_json()["ok"])
        dispose.assert_called_once()
        with mock.patch(
            "services.claims.disposition.set_disposition",
            side_effect=ValueError("invalid disposition"),
        ):
            self.assertEqual(
                client.post(
                    "/api/claims/c1/disposition", json={"choice": "Z"}
                ).status_code,
                400,
            )

    def test_set_scope_requires_postgres_and_delegates(self):
        service = FakeWriteService()
        client = self._client(service)
        with mock.patch("routes.claims._pg_read", return_value=False):
            self.assertEqual(
                client.post(
                    "/api/claims/c1/scope", json={"scope": "formal"}
                ).status_code,
                409,
            )
        with mock.patch("routes.claims._pg_read", return_value=True), mock.patch(
            "services.claims.service.set_scope",
            return_value={"claim_id": "c1", "scope": "formal"},
        ) as scoped:
            response = client.post(
                "/api/claims/c1/scope", json={"scope": "formal"}
            )
        self.assertEqual(response.status_code, 200)
        scoped.assert_called_once()

    def test_reanchor_requires_sentence_id_and_postgres(self):
        service = FakeWriteService()
        client = self._client(service)
        with mock.patch("routes.claims._pg_read", return_value=False):
            self.assertEqual(
                client.post(
                    "/api/claims/c1/evidence/e1/reanchor", json={}
                ).status_code,
                400,
            )
            self.assertEqual(
                client.post(
                    "/api/claims/c1/evidence/e1/reanchor",
                    json={"sentence_id": "s2"},
                ).status_code,
                400,
            )
        with mock.patch("routes.claims._pg_read", return_value=True), mock.patch(
            "services.evidence.reanchor.apply_candidate",
            return_value={"ok": True},
        ) as applied:
            response = client.post(
                "/api/claims/c1/evidence/e1/reanchor",
                json={"sentence_id": "s2"},
            )
        self.assertEqual(response.status_code, 200)
        applied.assert_called_once()

    def test_write_route_other_workspace_is_404(self):
        service = FakeWriteService(workspace_id="ws2")
        client = self._client(service)
        self.assertEqual(
            client.post("/api/claims/c1/note", json={"note": "x"}).status_code, 404
        )
        self.assertEqual(service.calls, [])


if __name__ == "__main__":
    unittest.main()
