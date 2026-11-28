"""H5 webhook signature/timestamp checks."""
import time
import hmac
import hashlib
import unittest

from services.h5_webhook import verify


class H5WebhookVerifyTests(unittest.TestCase):
    def _sign(self, body: bytes, ts: str, secret: str = "s3cret") -> str:
        digest = hmac.new(secret.encode(), (ts + ".").encode() + body, hashlib.sha256).hexdigest()
        return f"sha256={digest}"

    def test_valid_signature(self) -> None:
        body = b'{"counts":{"total":1}}'
        ts = str(int(time.time()))
        ok, reason = verify(body, ts, self._sign(body, ts), "s3cret")
        self.assertTrue(ok, reason)

    def test_old_timestamp_rejected(self) -> None:
        body = b"{}"
        ts = str(int(time.time()) - 301)
        ok, reason = verify(body, ts, self._sign(body, ts), "s3cret", now=time.time())
        self.assertFalse(ok)
        self.assertEqual(reason, "timestamp outside window")

    def test_tampered_body_rejected(self) -> None:
        ts = str(int(time.time()))
        signature = self._sign(b"original", ts)
        ok, reason = verify(b"tampered", ts, signature, "s3cret")
        self.assertFalse(ok)
        self.assertEqual(reason, "signature mismatch")

    def test_missing_secret_rejected(self) -> None:
        ok, reason = verify(b"{}", str(int(time.time())), "sha256=x", "")
        self.assertFalse(ok)
        self.assertIn("not configured", reason)


if __name__ == "__main__":
    unittest.main()
