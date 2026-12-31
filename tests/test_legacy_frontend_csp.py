"""CSP/nonce regression tests for legacy pages served by Flask."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from flask import Flask

from api_server_factory import _install_static_routes
from services.security.csp import (
    add_inline_script_nonce,
    content_security_policy,
)

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
INLINE_EVENT_RE = re.compile(r"""\son[a-z]+\s*=\s*(["'])[^"']*\1""", re.IGNORECASE)
INLINE_STYLE_RE = re.compile(r"""\sstyle\s*=\s*(["'])[^"']*\1""", re.IGNORECASE)
STYLE_BLOCK_RE = re.compile(r"<style\b", re.IGNORECASE)
INLINE_SCRIPT_RE = re.compile(
    r"<script(?![^>]*\bsrc\s*=)([^>]*)>", re.IGNORECASE
)
ACTION_RE = re.compile(
    r'data-action-(?:click|change)="([A-Za-z_$][\w$]*)"'
)
NONCE_RE = re.compile(r"script-src [^;]*'nonce-([0-9a-f]+)'")


class LegacyFrontendCspTests(unittest.TestCase):
    def _client(self):
        app = Flask(__name__)
        app.static_folder = str(FRONTEND)
        app.config["SCIPAL_SPA_FALLBACK"] = False
        _install_static_routes(app)
        return app.test_client()

    def test_legacy_pages_contain_no_inline_event_handlers(self) -> None:
        for page in sorted(FRONTEND.glob("*.html")):
            with self.subTest(page=page.name):
                text = page.read_text(encoding="utf-8")
                self.assertEqual(INLINE_EVENT_RE.findall(text), [])

    def test_legacy_pages_and_scripts_contain_no_inline_styles(self) -> None:
        paths = [*sorted(FRONTEND.glob("*.html")), *sorted((FRONTEND / "src").glob("*.js"))]
        for path in paths:
            with self.subTest(path=path.name):
                text = path.read_text(encoding="utf-8")
                self.assertEqual(INLINE_STYLE_RE.findall(text), [])
                self.assertEqual(STYLE_BLOCK_RE.findall(text), [])
                if path.suffix == ".html":
                    self.assertIn(
                        f'href="/css/{path.stem}.css"', text
                    )
                    self.assertIn(
                        'href="/css/inline-utilities.css"', text
                    )
                if path.suffix == ".js":
                    self.assertNotIn("<style", text.lower())

    def test_every_delegated_action_has_a_page_function(self) -> None:
        for page in sorted(FRONTEND.glob("*.html")):
            text = page.read_text(encoding="utf-8")
            for name in sorted(set(ACTION_RE.findall(text))):
                with self.subTest(page=page.name, action=name):
                    self.assertRegex(
                        text,
                        rf"(?:async\s+)?function\s+{re.escape(name)}\b",
                    )

    def test_every_legacy_page_loads_the_event_delegate(self) -> None:
        for page in sorted(FRONTEND.glob("*.html")):
            with self.subTest(page=page.name):
                text = page.read_text(encoding="utf-8")
                self.assertIn('/src/legacy-events.js', text)
                self.assertIn('/vendor/purify.min.js', text)
                self.assertIn('/src/trusted-types.js', text)
                self.assertLess(
                    text.index('/vendor/purify.min.js'),
                    text.index('/src/trusted-types.js'),
                )
                self.assertLess(
                    text.index('/src/trusted-types.js'),
                    text.index('/src/legacy-events.js'),
                )

    def test_trusted_types_default_policy_uses_dompurify(self) -> None:
        text = (FRONTEND / "src" / "trusted-types.js").read_text(encoding="utf-8")
        self.assertIn('createPolicy("default"', text)
        self.assertIn("DOMPurify.sanitize", text)

    def test_html_responses_add_a_matching_nonce_to_inline_scripts(self) -> None:
        client = self._client()
        for page in sorted(FRONTEND.glob("*.html")):
            with self.subTest(page=page.name):
                response = client.get(f"/{page.name}")
                try:
                    self.assertEqual(response.status_code, 200)
                    csp = response.headers["Content-Security-Policy"]
                    nonce_match = NONCE_RE.search(csp)
                    self.assertIsNotNone(nonce_match, csp)
                    nonce = nonce_match.group(1)
                    self.assertNotIn("'unsafe-inline'", nonce_match.group(0))
                    self.assertNotIn("'unsafe-inline'", csp)
                    self.assertIn("default-src 'self'", csp)
                    self.assertIn("style-src 'self';", csp)
                    self.assertIn("object-src 'none'", csp)
                    self.assertIn("base-uri 'self'", csp)
                    self.assertIn("require-trusted-types-for 'script'", csp)
                    self.assertIn("trusted-types default dompurify vue", csp)
                    self.assertEqual(response.headers["Cache-Control"], "no-store")
                    body = response.get_data(as_text=True)
                    inline_tags = INLINE_SCRIPT_RE.findall(body)
                    for attributes in inline_tags:
                        self.assertIn(f'nonce="{nonce}"', attributes)
                finally:
                    response.close()

    def test_nonce_is_fresh_per_html_response(self) -> None:
        client = self._client()
        first = client.get("/index.html")
        second = client.get("/index.html")
        try:
            first_nonce = NONCE_RE.search(
                first.headers["Content-Security-Policy"]
            ).group(1)
            second_nonce = NONCE_RE.search(
                second.headers["Content-Security-Policy"]
            ).group(1)
            self.assertNotEqual(first_nonce, second_nonce)
        finally:
            first.close()
            second.close()

    def test_external_page_css_and_utilities_are_served(self) -> None:
        client = self._client()
        for page in sorted(FRONTEND.glob("*.html")):
            with self.subTest(page=page.name):
                response = client.get(f"/css/{page.stem}.css")
                try:
                    self.assertEqual(response.status_code, 200)
                    self.assertIn("text/css", response.content_type)
                    self.assertTrue(response.get_data())
                finally:
                    response.close()
        response = client.get("/css/inline-utilities.css")
        try:
            self.assertEqual(response.status_code, 200)
            self.assertIn("text/css", response.content_type)
        finally:
            response.close()

    def test_nonce_helper_preserves_external_scripts(self) -> None:
        html = (
            '\ufeff<script>alert(1)</script>'
            '<script src="/src/app.js"></script>'
        )
        result = add_inline_script_nonce(html, "a" * 32)
        self.assertIn(f'<script nonce="{"a" * 32}">', result)
        self.assertIn('<script src="/src/app.js">', result)
        self.assertEqual(result.count('nonce="'), 1)
        self.assertIn("nonce-", content_security_policy("a" * 32))


if __name__ == "__main__":
    unittest.main()
