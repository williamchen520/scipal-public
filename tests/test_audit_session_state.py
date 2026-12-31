"""P1-03 regression tests: session cookie, secret key, shared review store."""

from __future__ import annotations

import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from api_server_factory import AppConfig, create_app
from services.review.models import (
    EvidenceCard,
    ReviewDraft,
    ReviewOutput,
    ReviewOutline,
    ReviewSentence,
    SentenceStatus,
)
from services.review.outline_store import OutlineStore
from services.review.review_store import FileReviewStore


def _output():
    card = EvidenceCard(evidence_id="ev1", paper_id="p1", para_id="a1", content="c")
    sentence = ReviewSentence(
        sentence_id="s1",
        section_id="sec1",
        text="claim",
        evidence_ids=["ev1"],
        status=SentenceStatus.VERIFIED,
    )
    draft = ReviewDraft(
        topic="demo",
        outline=ReviewOutline(topic="demo"),
        sentences=[sentence],
        evidence_cards={"ev1": card},
    )
    return ReviewOutput(topic="demo", markdown="# demo"), draft, [card]


class SharedReviewStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)

    def test_review_visible_across_store_instances(self) -> None:
        first = FileReviewStore(self.tmp.name, ttl_seconds=60)
        second = FileReviewStore(self.tmp.name, ttl_seconds=60)
        output, draft, cards = _output()
        review_id = first.store(output, draft, cards)
        entry = second.get(review_id)
        self.assertIsNotNone(entry)
        self.assertEqual(entry["markdown"], "# demo")
        self.assertEqual(second.get_sentence(review_id, "s1")["sentence"]["text"], "claim")
        self.assertEqual(second.get_evidence(review_id, "ev1")["content"], "c")

    def test_review_survives_restart(self) -> None:
        output, draft, cards = _output()
        review_id = FileReviewStore(self.tmp.name, ttl_seconds=60).store(
            output, draft, cards
        )
        restarted = FileReviewStore(self.tmp.name, ttl_seconds=60)
        self.assertIsNotNone(restarted.get(review_id))

    def test_expired_review_is_removed(self) -> None:
        store = FileReviewStore(self.tmp.name, ttl_seconds=1)
        output, draft, cards = _output()
        review_id = store.store(output, draft, cards)
        with mock.patch("services.review.review_store.time.time", return_value=10**12):
            self.assertIsNone(store.get(review_id))

    def test_invalid_review_id_is_not_a_path(self) -> None:
        store = FileReviewStore(self.tmp.name, ttl_seconds=60)
        self.assertIsNone(store.get("../../etc/passwd"))
        self.assertIsNone(store.get("rev_/../x"))


class OutlineStoreAtomicWriteTests(unittest.TestCase):
    def test_concurrent_saves_leave_valid_json(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            store = OutlineStore(data_dir=tmp)
            errors = []

            def write(index: int) -> None:
                try:
                    store.save("shared", f"topic-{index}", {"sections": [index]})
                except Exception as exc:  # noqa: BLE001
                    errors.append(exc)

            threads = [threading.Thread(target=write, args=(index,)) for index in range(8)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
            self.assertEqual(errors, [])
            loaded = store.load("shared")
            self.assertIsNotNone(loaded)
            self.assertEqual(loaded["outline"]["sections"][0] in range(8), True)
            json.dumps(loaded)


class SessionConfigTests(unittest.TestCase):
    def _create(self, env: dict):
        with mock.patch.dict(os.environ, env, clear=False):
            return create_app(
                AppConfig(strict_env=False, bootstrap_tenancy=False, load_plugins=False)
            )

    def test_secure_cookie_defaults_for_production_and_staging(self) -> None:
        base = {
            "SCIPAL_SECRET_KEY": "s" * 40,
            "SCIPAL_URL_SECRET": "u" * 20,
            "SCIPAL_AUDIT_HMAC_KEY": "a" * 40,
            "SCIPAL_SESSION_COOKIE_SECURE": "",
            "GUNICORN_WORKERS": "1",
            "SCIPAL_AUTH_REQUIRED": "1",
        }
        for value in ("production", "staging"):
            with self.subTest(env=value):
                with mock.patch.dict(
                    os.environ, {**base, "SCIPAL_ENV": value}, clear=False
                ):
                    app = create_app(
                        AppConfig(
                            strict_env=False, bootstrap_tenancy=False, load_plugins=False
                        )
                    )
                self.assertTrue(app.config["SESSION_COOKIE_SECURE"])

    def test_missing_secret_outside_loopback_fails(self) -> None:
        env = {
            "SCIPAL_ENV": "development",
            "SCIPAL_HOST": "0.0.0.0",
            "SCIPAL_SECRET_KEY": "",
            "GUNICORN_WORKERS": "1",
        }
        with mock.patch.dict(os.environ, env, clear=False):
            os.environ.pop("SCIPAL_SECRET_KEY", None)
            with self.assertRaises(RuntimeError):
                create_app(
                    AppConfig(strict_env=False, bootstrap_tenancy=False, load_plugins=False)
                )

    def test_missing_secret_in_prod_mode_fails_even_without_scipal_env(self) -> None:
        env = {
            "APP_MODE": "PROD_MODE",
            "SCIPAL_SECRET_KEY": "",
            "SCIPAL_HOST": "",
            "SCIPAL_URL_SECRET": "u" * 20,
            "SCIPAL_AUDIT_HMAC_KEY": "a" * 40,
            "SCIPAL_ENV": "development",
            "GUNICORN_WORKERS": "1",
        }
        with mock.patch.dict(os.environ, env, clear=False):
            os.environ.pop("SCIPAL_SECRET_KEY", None)
            with self.assertRaises(RuntimeError):
                create_app(
                    AppConfig(strict_env=False, bootstrap_tenancy=False, load_plugins=False)
                )

    def test_prod_mode_defaults_to_secure_cookie(self) -> None:
        env = {
            "APP_MODE": "PROD_MODE",
            "SCIPAL_ENV": "",
            "SCIPAL_SECRET_KEY": "s" * 40,
            "SCIPAL_URL_SECRET": "u" * 20,
            "SCIPAL_AUDIT_HMAC_KEY": "a" * 40,
            "GUNICORN_WORKERS": "1",
            "SCIPAL_AUTH_REQUIRED": "1",
        }
        with mock.patch.dict(os.environ, env, clear=False):
            os.environ.pop("SCIPAL_SESSION_COOKIE_SECURE", None)
            app = create_app(
                AppConfig(strict_env=False, bootstrap_tenancy=False, load_plugins=False)
            )
        self.assertTrue(app.config["SESSION_COOKIE_SECURE"])

    def test_invalid_cookie_secure_setting_fails_closed(self) -> None:
        env = {
            "APP_MODE": "DEV_MODE",
            "SCIPAL_ENV": "development",
            "SCIPAL_SECRET_KEY": "s" * 40,
            "SCIPAL_URL_SECRET": "u" * 20,
            "SCIPAL_AUDIT_HMAC_KEY": "a" * 40,
            "GUNICORN_WORKERS": "1",
            "SCIPAL_SESSION_COOKIE_SECURE": "ture",
        }
        with mock.patch.dict(os.environ, env, clear=False):
            with self.assertRaises(RuntimeError):
                create_app(
                    AppConfig(strict_env=False, bootstrap_tenancy=False, load_plugins=False)
                )

    def test_multi_worker_without_pg_dsn_fails(self) -> None:
        env = {
            "SCIPAL_ENV": "development",
            "SCIPAL_HOST": "127.0.0.1",
            "SCIPAL_SECRET_KEY": "s" * 40,
            "GUNICORN_WORKERS": "2",
            "SCIPAL_CORE_DSN": "",
            "SCIPAL_AUTH_DSN": "",
            "SCIPAL_PG_DSN": "",
        }
        with mock.patch.dict(os.environ, env, clear=False):
            with self.assertRaises(RuntimeError):
                create_app(
                    AppConfig(strict_env=False, bootstrap_tenancy=False, load_plugins=False)
                )


if __name__ == "__main__":
    unittest.main()
