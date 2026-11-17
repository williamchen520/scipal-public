from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from flask import Flask

from routes.ledger import build_ledger_blueprint
from services.audit.ledger_store import save


class LedgerApiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = os.environ.get("SCIPAL_LEDGER_PATH")
        self.old_actions = os.environ.get("SCIPAL_LEDGER_ACTIONS_PATH")
        os.environ["SCIPAL_LEDGER_PATH"] = str(Path(self.tmp.name) / "ledgers.jsonl")
        os.environ["SCIPAL_LEDGER_ACTIONS_PATH"] = str(Path(self.tmp.name) / "actions.jsonl")
        save({"answer_id": "a1", "query": "q", "created_at": "now", "summary": {"evidence": 1}})
        app = Flask(__name__)
        app.secret_key = "test"
        app.register_blueprint(build_ledger_blueprint())
        self.client = app.test_client()
        with self.client.session_transaction() as session:
            session["user_id"] = "u"

    def tearDown(self):
        if self.old is None:
            os.environ.pop("SCIPAL_LEDGER_PATH", None)
        else:
            os.environ["SCIPAL_LEDGER_PATH"] = self.old
        if self.old_actions is None:
            os.environ.pop("SCIPAL_LEDGER_ACTIONS_PATH", None)
        else:
            os.environ["SCIPAL_LEDGER_ACTIONS_PATH"] = self.old_actions
        self.tmp.cleanup()

    def test_list_and_get(self):
        body = self.client.get("/api/audit/ledgers").get_json()
        self.assertEqual(body["ledgers"][0]["answer_id"], "a1")
        self.assertEqual(self.client.get("/api/audit/ledgers/a1").status_code, 200)
        self.assertEqual(self.client.get("/api/audit/ledgers/missing").status_code, 404)

    def test_record_action(self):
        response = self.client.post("/api/audit/ledgers/a1/actions", json={"action": "accept", "target_id": "cl_1"})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(self.client.get("/api/audit/ledgers/a1/actions").get_json()["actions"][0]["action"], "accept")

    def test_requires_login(self):
        client = Flask(__name__).test_client()
        client.application.register_blueprint(build_ledger_blueprint())
        self.assertEqual(client.get("/api/audit/ledgers").status_code, 401)
