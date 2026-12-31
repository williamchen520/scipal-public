"""P1-05 / V-08 static regression tests for legacy frontend XSS sinks.

Scope and honesty note:
This is a *static heuristic* guard over ``frontend/*.html`` and
``frontend/src/*.js``.  It parses every ``innerHTML`` assignment, validates the
template-literal interpolations it contains, checks URL attributes, and asserts
that the small set of indirect HTML builders (helper functions and pre-built
escaped fragments) remain escaped.  It is not a browser/DOM XSS scanner and does
not perform full data-flow analysis; manually audited allow-lists below must be
kept in sync with the code they describe.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
FRONTEND_FILES = sorted(FRONTEND.glob("*.html")) + sorted((FRONTEND / "src").glob("*.js"))

# Escapers that actually HTML-escape their argument.  ``encodeURIComponent`` is
# accepted because it percent-encodes < > & " and is only used for URL values.
SAFE_ESCAPERS = ("esc", "escapeHtml", "safeUrl", "encodeURIComponent")

# Helpers that return HTML which has been manually audited to escape every
# server-provided field (each helper is asserted below).
SAFE_HTML_BUILDERS = (
    "evidenceBlock",
    "statePill",
    "pill",
    "ageText",
    "renderMarkdownWithCitations",
)

# Local variables holding pre-built, escaped HTML fragments.  Every declaration
# is validated by the same expression checker (except declarations that build up
# their value incrementally; those are covered by explicit tests).
FRAGMENT_VARS = {
    "code.html": {"params", "files", "cites"},
    "claims.html": {"checks", "rows"},
    "compare.html": {"options"},
    "annotations.html": {"lines", "dots", "labels"},
    "artifacts.html": {"bits"},
    "src/pdf_viewer.js": {"html"},
}
INCREMENTAL_FRAGMENT_VARS = {("artifacts.html", "bits"), ("src/pdf_viewer.js", "html")}

URL_ATTR_RE = re.compile(r'(?<![\w-])(?:href|src)\s*=\s*(["\'])(.*?)\1', re.S)
SAFE_URL_EXPR_RE = re.compile(r'^(?:(?:esc|escapeHtml)\(\s*)?(?:safeUrl|encodeURIComponent)\(')
INLINE_HANDLER_RE = re.compile(r'''\bon[a-z]+\s*=\s*(["'])((?:(?!\1).)*\$\{(?:(?!\1).)*)\1''', re.S)


# ---------------------------------------------------------------------------
# Minimal JS-aware scanning helpers (no third-party parser dependency)
# ---------------------------------------------------------------------------
def skip_string(text: str, i: int) -> int:
    quote = text[i]
    i += 1
    while i < len(text):
        c = text[i]
        if c == "\\":
            i += 2
            continue
        if c == quote:
            return i + 1
        i += 1
    return i


def skip_comment(text: str, i: int) -> int:
    if text.startswith("//", i):
        j = text.find("\n", i)
        return len(text) if j < 0 else j + 1
    if text.startswith("/*", i):
        j = text.find("*/", i + 2)
        return len(text) if j < 0 else j + 2
    return i


def skip_template_end(text: str, i: int) -> int:
    """``i`` is at an opening backtick; return index just after the closing one."""
    i += 1
    while i < len(text):
        c = text[i]
        if c == "\\":
            i += 2
            continue
        if c == "`":
            return i + 1
        if c == "$" and i + 1 < len(text) and text[i + 1] == "{":
            i = skip_template_expr(text, i + 2)
            continue
        i += 1
    return i


def skip_template_expr(text: str, i: int) -> int:
    """``i`` is just after ``${``; return index just after the matching ``}``."""
    depth = 1
    while i < len(text):
        c = text[i]
        if c in "'\"":
            i = skip_string(text, i)
            continue
        if c == "`":
            i = skip_template_end(text, i)
            continue
        if c == "/" and i + 1 < len(text) and text[i + 1] in "/*":
            ni = skip_comment(text, i)
            if ni != i:
                i = ni
                continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return i


def top_templates(expr: str):
    """Yield ``(start, end)`` spans for template literals at the top level."""
    i = 0
    n = len(expr)
    while i < n:
        c = expr[i]
        if c in "'\"":
            i = skip_string(expr, i)
            continue
        if c == "/" and i + 1 < n and expr[i + 1] in "/*":
            ni = skip_comment(expr, i)
            if ni != i:
                i = ni
                continue
        if c == "`":
            j = skip_template_end(expr, i)
            yield (i, j)
            i = j
            continue
        i += 1


def top_interpolations(tpl: str):
    """Yield the raw ``${...}`` expressions at the top level of a template literal."""
    i = 1
    end = len(tpl) - 1
    while i < end:
        c = tpl[i]
        if c == "\\":
            i += 2
            continue
        if c == "$" and i + 1 < end and tpl[i + 1] == "{":
            e = skip_template_expr(tpl, i + 2)
            yield tpl[i + 2 : e - 1]
            i = e
            continue
        i += 1


def match_close(text: str, i: int) -> int:
    pairs = {"(": ")", "[": "]", "{": "}"}
    stack = [text[i]]
    i += 1
    while i < len(text):
        c = text[i]
        if c in "'\"":
            i = skip_string(text, i)
            continue
        if c == "`":
            i = skip_template_end(text, i)
            continue
        if c == "/" and i + 1 < len(text) and text[i + 1] in "/*":
            ni = skip_comment(text, i)
            if ni != i:
                i = ni
                continue
        if c in "([{":
            stack.append(c)
        elif c in ")]}":
            if not stack or pairs[stack[-1]] != c:
                return -1
            stack.pop()
            if not stack:
                return i + 1
        i += 1
    return -1


def strip_outer_parens(s: str) -> str:
    s = s.strip()
    while s.startswith("("):
        close = match_close(s, 0)
        if close == len(s):
            s = s[1:-1].strip()
        else:
            break
    return s


def split_top_level(text: str, ops: tuple[str, ...]) -> list[str]:
    parts: list[str] = []
    start = 0
    i = 0
    n = len(text)
    depth = 0
    while i < n:
        c = text[i]
        if c in "'\"":
            i = skip_string(text, i)
            continue
        if c == "`":
            i = skip_template_end(text, i)
            continue
        if c in "([{":
            depth += 1
            i += 1
            continue
        if c in ")]}":
            depth -= 1
            i += 1
            continue
        if depth == 0:
            hit = None
            for op in ops:
                if text.startswith(op, i):
                    hit = op
                    break
            if hit is not None:
                if hit == "+" and (
                    (i + 1 < n and text[i + 1] == "+") or (i > 0 and text[i - 1] == "+")
                ):
                    i += 1
                    continue
                parts.append(text[start:i])
                i += len(hit)
                start = i
                continue
        i += 1
    parts.append(text[start:])
    return parts


def split_ternary(text: str):
    """Return ``(cond, then, else)`` for a top-level ternary, else ``None``."""
    i = 0
    n = len(text)
    depth = 0
    qpos = -1
    qdepth = 0
    while i < n:
        c = text[i]
        if c in "'\"":
            i = skip_string(text, i)
            continue
        if c == "`":
            i = skip_template_end(text, i)
            continue
        if c in "([{":
            depth += 1
            i += 1
            continue
        if c in ")]}":
            depth -= 1
            i += 1
            continue
        if c == "?":
            nxt = text[i + 1] if i + 1 < n else ""
            if nxt in ".?":
                i += 1
                continue
            if qpos < 0:
                qpos = i
                qdepth = 0
            else:
                qdepth += 1
            i += 1
            continue
        if c == ":" and qpos >= 0 and depth == 0:
            if qdepth > 0:
                qdepth -= 1
            else:
                return text[:qpos], text[qpos + 1 : i], text[i + 1 :]
        i += 1
    return None


def is_literal(atom: str) -> bool:
    atom = atom.strip()
    if not atom:
        return True
    if re.fullmatch(r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'', atom, re.S):
        return True
    if re.fullmatch(r"\d+(?:\.\d+)?", atom):
        return True
    return atom in ("true", "false", "null", "undefined")


def has_unquoted_plus(s: str) -> bool:
    j = 0
    while j < len(s):
        ch = s[j]
        if ch in "'\"":
            j = skip_string(s, j)
            continue
        if ch == "+":
            return True
        j += 1
    return False


def find_innerhtml_rhs(text: str):
    """Yield ``(line, rhs)`` for every ``innerHTML =`` / ``+=`` assignment."""
    for m in re.finditer(r"\binnerHTML\b", text):
        i = m.end()
        n = len(text)
        while i < n and text[i] in " \t\r\n":
            i += 1
        if text.startswith("+=", i):
            i += 2
        elif text.startswith("=", i):
            i += 1
        else:
            continue
        while i < n and text[i] in " \t\r\n":
            i += 1
        start = i
        depth = 0
        while i < n:
            c = text[i]
            if c in "'\"":
                i = skip_string(text, i)
                continue
            if c == "`":
                i = skip_template_end(text, i)
                continue
            if c == "/" and i + 1 < n and text[i + 1] in "/*":
                ni = skip_comment(text, i)
                if ni != i:
                    i = ni
                    continue
            if c in "([{":
                depth += 1
            elif c in ")]}":
                depth -= 1
            elif c == ";" and depth <= 0:
                break
            i += 1
        rhs = text[start:i].rstrip()
        line = text.count("\n", 0, m.start()) + 1
        yield line, rhs


class _InnerHtmlChecker:
    """Validates expressions rendered by ``innerHTML`` for a single source file."""

    def __init__(self, rel: str):
        self.rel = rel
        self.errors: list[str] = []
        self.fragment_vars = FRAGMENT_VARS.get(rel, set())
        self.used_fragment_vars: set[str] = set()

    def error(self, message: str) -> None:
        self.errors.append(message)

    def check_template(self, tpl: str, where: str) -> None:
        for expr in top_interpolations(tpl):
            self.check_expr(expr, where)
        for m in URL_ATTR_RE.finditer(tpl):
            value = m.group(2)
            for expr in top_interpolations("`" + value + "`"):
                expr = expr.strip()
                if not SAFE_URL_EXPR_RE.match(expr):
                    self.error(
                        f"{where}: URL attribute interpolation is not URL-safe: ${{{expr[:120]}}}"
                    )

    def check_expr(self, expr: str, where: str) -> None:
        expr = expr.strip()
        if not expr:
            return
        out: list[str] = []
        i = 0
        n = len(expr)
        while i < n:
            c = expr[i]
            if c in "'\"":
                j = skip_string(expr, i)
                out.append(expr[i:j])
                i = j
                continue
            if c == "/" and i + 1 < n and expr[i + 1] in "/*":
                ni = skip_comment(expr, i)
                if ni != i:
                    out.append(" ")
                    i = ni
                    continue
            if c == "`":
                j = skip_template_end(expr, i)
                self.check_template(expr[i:j], where)
                out.append('"__TPL__"')
                i = j
                continue
            out.append(c)
            i += 1
        replaced = strip_outer_parens("".join(out).strip())
        if not replaced:
            return
        tern = split_ternary(replaced)
        if tern:
            _, then_expr, else_expr = tern
            self.check_expr(then_expr, where)
            self.check_expr(else_expr, where)
            return
        for ops in (("||", "??"), ("+",)):
            parts = split_top_level(replaced, ops)
            if len(parts) > 1:
                for part in parts:
                    self.check_expr(part, where)
                return
        atom = strip_outer_parens(replaced)
        if not atom or is_literal(atom) or atom == '"__TPL__"':
            return
        call = re.match(r"^([A-Za-z_$][\w$]*)\s*\(", atom)
        if call:
            name = call.group(1)
            if name in SAFE_ESCAPERS or name in SAFE_HTML_BUILDERS:
                return
            self.error(f"{where}: unescaped call expression: ${{{atom[:140]}}}")
            return
        if atom in self.fragment_vars:
            self.used_fragment_vars.add(atom)
            return
        if re.fullmatch(r'[A-Za-z_$][\w$]*\.join\(\s*(?:"[^"]*"|\'[^\']*\')\s*\)', atom):
            base = atom.split(".", 1)[0]
            if base in self.fragment_vars:
                self.used_fragment_vars.add(base)
                return
        if "__TPL__" in atom and re.fullmatch(
            r'\[.*\]\.join\(\s*(?:""|\'\'|"[^"]*"|\'[^\']*\')\s*\)', atom, re.S
        ):
            if has_unquoted_plus(atom):
                self.error(f"{where}: concatenation inside HTML array fragment: ${{{atom[:140]}}}")
            return
        if ".map(" in atom and (
            "__TPL__" in atom or re.search(r"\.map\(\s*(esc|escapeHtml)\s*\)", atom)
        ):
            if has_unquoted_plus(atom):
                self.error(f"{where}: concatenation inside HTML map fragment: ${{{atom[:140]}}}")
            return
        self.error(f"{where}: unescaped interpolation: ${{{atom[:140]}}}")

    def check_fragment_declarations(self, text: str) -> None:
        for name in sorted(self.fragment_vars):
            pattern = re.compile(r"\b(?:const|let|var)\s+" + re.escape(name) + r"\s*=(?!=)")
            declarations = list(pattern.finditer(text))
            if not declarations and name in self.used_fragment_vars and (
                (self.rel, name) not in INCREMENTAL_FRAGMENT_VARS
            ):
                self.error(f"escaped fragment variable '{name}' is used but has no declaration")
            if (self.rel, name) in INCREMENTAL_FRAGMENT_VARS:
                continue
            for m in declarations:
                i = m.end()
                n = len(text)
                while i < n and text[i] in " \t\r\n":
                    i += 1
                start = i
                depth = 0
                while i < n:
                    c = text[i]
                    if c in "'\"":
                        i = skip_string(text, i)
                        continue
                    if c == "`":
                        i = skip_template_end(text, i)
                        continue
                    if c == "/" and i + 1 < n and text[i + 1] in "/*":
                        ni = skip_comment(text, i)
                        if ni != i:
                            i = ni
                            continue
                    if c in "([{":
                        depth += 1
                    elif c in ")]}":
                        depth -= 1
                    elif c == ";" and depth <= 0:
                        break
                    i += 1
                rhs = text[start:i].strip()
                line = text.count("\n", 0, m.start()) + 1
                self.check_expr(rhs, f"decl {name} line {line}")


def scan_frontend() -> tuple[int, dict[str, list[str]], list[str]]:
    """Return ``(assignment_count, errors_by_file, scanned_rel_paths)``."""
    errors: dict[str, list[str]] = {}
    scanned: list[str] = []
    count = 0
    for path in FRONTEND_FILES:
        rel = path.relative_to(FRONTEND).as_posix()
        text = path.read_text(encoding="utf-8")
        rows = list(find_innerhtml_rhs(text))
        if not rows and rel not in FRAGMENT_VARS:
            continue
        scanned.append(rel)
        count += len(rows)
        checker = _InnerHtmlChecker(rel)
        for line, rhs in rows:
            checker.check_expr(rhs, f"line {line}")
        checker.check_fragment_declarations(text)
        if checker.errors:
            errors[rel] = checker.errors
    return count, errors, scanned


def read_frontend(rel: str) -> str:
    return (FRONTEND / rel).read_text(encoding="utf-8")


class FrontendXssAuditTests(unittest.TestCase):
    def test_scanner_self_test_flags_unescaped_and_unsafe_urls(self) -> None:
        unescaped = _InnerHtmlChecker("imports.html")
        unescaped.check_expr("`<div>${item.error}</div>`", "self-test")
        self.assertTrue(any("unescaped" in e for e in unescaped.errors))

        unsafe_url = _InnerHtmlChecker("code.html")
        unsafe_url.check_expr('`<a href="${esc(url)}">x</a>`', "self-test")
        self.assertTrue(any("URL-safe" in e for e in unsafe_url.errors))

        safe = _InnerHtmlChecker("code.html")
        safe.check_expr('`<a href="${safeUrl(url)}">${esc(label)}</a>`', "self-test")
        self.assertEqual(safe.errors, [])

    def test_no_unescaped_innerhtml_interpolations(self) -> None:
        count, errors, scanned = scan_frontend()
        self.assertGreater(count, 0)
        for required in (
            "imports.html",
            "artifacts.html",
            "code.html",
            "projects.html",
            "watch.html",
            "arbitration.html",
            "claims.html",
            "reviews.html",
            "trace.html",
            "compare.html",
            "src/pdf_viewer.js",
            "src/history_panel.js",
            "src/libraries.js",
            "src/paper.js",
            "src/references.js",
        ):
            self.assertIn(required, scanned)
        detail = "\n".join(
            f"{rel}:\n  - " + "\n  - ".join(items) for rel, items in sorted(errors.items())
        )
        self.assertEqual(errors, {}, f"unescaped innerHTML interpolations:\n{detail}")

    def test_every_innerhtml_assignment_is_parsed(self) -> None:
        """Guard against unsupported assignment shapes silently skipping the scan."""
        for path in FRONTEND_FILES:
            rel = path.relative_to(FRONTEND).as_posix()
            text = path.read_text(encoding="utf-8")
            expected = len(re.findall(r"\binnerHTML\s*(?:\+=|=)(?!=)", text))
            actual = len(list(find_innerhtml_rhs(text)))
            with self.subTest(file=rel):
                self.assertEqual(expected, actual)

    def test_innerhtml_pages_define_escape_helper(self) -> None:
        for path in FRONTEND_FILES:
            rel = path.relative_to(FRONTEND).as_posix()
            text = path.read_text(encoding="utf-8")
            if not list(find_innerhtml_rhs(text)):
                continue
            with self.subTest(file=rel):
                self.assertRegex(
                    text,
                    r"\b(?:function\s+(?:esc|escapeHtml|escape)\b|"
                    r"(?:const|let|var)\s+(?:esc|escapeHtml|escape)\s*=|"
                    r"function\s+escapeHtml\s*\()",
                    f"{rel} uses innerHTML but defines no escape helper",
                )

    def test_escape_helpers_cover_all_html_metacharacters(self) -> None:
        for path in FRONTEND_FILES:
            rel = path.relative_to(FRONTEND).as_posix()
            text = path.read_text(encoding="utf-8")
            if not list(find_innerhtml_rhs(text)):
                continue
            with self.subTest(file=rel):
                compact = re.sub(r"\s+", "", text)
                if "[&<>\"']" in text:
                    continue
                for ch in ("&", "<", ">", '"', "'"):
                    self.assertIn(f'.replace(/{ch}/g', compact, f"{rel}: escape helper misses {ch}")

    # ------------------------------------------------------------------
    # URL attributes and protocol validation
    # ------------------------------------------------------------------
    def test_url_attributes_are_encoded_or_validated(self) -> None:
        failures: list[str] = []
        for path in FRONTEND_FILES:
            rel = path.relative_to(FRONTEND).as_posix()
            text = path.read_text(encoding="utf-8")
            for m in URL_ATTR_RE.finditer(text):
                value = m.group(2)
                for expr in top_interpolations("`" + value + "`"):
                    expr = expr.strip()
                    if not SAFE_URL_EXPR_RE.match(expr):
                        failures.append(f"{rel}: URL attribute uses ${{{expr[:120]}}}")
        self.assertEqual(failures, [], "URL attributes must use safeUrl/encodeURIComponent")

    def test_no_javascript_or_data_html_urls_in_frontend(self) -> None:
        for path in FRONTEND_FILES:
            rel = path.relative_to(FRONTEND).as_posix()
            text = path.read_text(encoding="utf-8").lower()
            with self.subTest(file=rel):
                self.assertNotIn("javascript:", text)
                self.assertNotIn("data:text/html", text)

    def test_safe_url_helpers_reject_non_http_protocols(self) -> None:
        for rel in ("code.html", "projects.html", "trace.html"):
            text = read_frontend(rel)
            with self.subTest(file=rel):
                self.assertIn("new URL(raw, window.location.origin)", text)
                self.assertIn('url.protocol !== "http:"', text)
                self.assertIn('url.protocol !== "https:"', text)

    def test_known_url_attribute_sinks_use_safe_helpers(self) -> None:
        code = read_frontend("code.html")
        for needle in (
            'href="${safeUrl(h.source_url)}"',
            'href="${safeUrl(body.source_url)}"',
            'href="${safeUrl(c.source_url)}"',
        ):
            self.assertIn(needle, code)
        for forbidden in ("esc(h.source_url)", "esc(body.source_url)", "esc(c.source_url)"):
            self.assertNotIn(forbidden, code)

        projects = read_frontend("projects.html")
        self.assertIn('href="${safeUrl(x.href)}"', projects)

        trace = read_frontend("trace.html")
        self.assertIn("safeUrl(data.image_url)", trace)
        self.assertIn("crop.src = imageUrl", trace)
        self.assertNotIn("crop.src = data.image_url", trace)

        compare = read_frontend("compare.html")
        self.assertIn("encodeURIComponent(select.value)", compare)
        self.assertIn("encodeURIComponent(paper ? (paper.title || '') : '')", compare)
        self.assertNotIn("window.open(`/viewer-vue.html?file=/api/papers/${select.value}", compare)

    # ------------------------------------------------------------------
    # Dynamic inline event handlers are JS-string contexts and need JSON
    # stringification in addition to HTML escaping.
    # ------------------------------------------------------------------
    def test_dynamic_inline_event_handlers_are_js_string_safe(self) -> None:
        hits: list[tuple[str, str]] = []
        for path in FRONTEND_FILES:
            rel = path.relative_to(FRONTEND).as_posix()
            text = path.read_text(encoding="utf-8")
            for m in INLINE_HANDLER_RE.finditer(text):
                hits.append((rel, m.group(2)))
        allowed = [
            (rel, value)
            for rel, value in hits
            if rel == "projects.html" and "esc(JSON.stringify(m.user_id))" in value
        ]
        unexpected = [hit for hit in hits if hit not in allowed]
        self.assertEqual(
            unexpected,
            [],
            "server data in inline on* handlers must be JSON-stringified and escaped",
        )

    # ------------------------------------------------------------------
    # Explicit regression assertions for the audit's called-out fields
    # ------------------------------------------------------------------
    def test_imports_error_and_item_fields_are_escaped(self) -> None:
        text = read_frontend("imports.html")
        for needle in (
            "${esc(row.import_id)}",
            "${esc(row.status)}",
            "${esc(row.items)}",
            "${esc(item.item_id)}",
            "${esc(item.status)}",
            "${esc(stageText(item))}",
            "${esc(item.source_kind || '')}",
            "${esc(item.source_uri || '')}",
            "${esc(err)}",
            "${esc(item.error_code)}",
            "data-fix-metadata=\"${esc(item.item_id)}\"",
            "data-open-history=\"${esc(row.import_id)}\"",
        ):
            self.assertIn(needle, text)
        self.assertNotIn('onclick="fixMetadata(', text)
        self.assertNotIn('onclick="loadHistoryItem(', text)

    def test_artifacts_revision_fields_are_escaped_and_encoded(self) -> None:
        text = read_frontend("artifacts.html")
        for needle in (
            "${esc(r.revision)}",
            "${esc(r.size_bytes)}",
            "encodeURIComponent(r.revision)",
            "data-restore-revision=\"${esc(r.revision)}\"",
        ):
            self.assertIn(needle, text)
        revisions_block = text.split("async function loadRevisions()", 1)[1].split(
            "async function restoreRevision", 1
        )[0]
        self.assertNotIn("${r.revision}", revisions_block)
        self.assertNotIn("${r.size_bytes}", revisions_block)
        self.assertNotIn('onclick="restoreRevision(', text)

    def test_watch_ids_are_escaped(self) -> None:
        text = read_frontend("watch.html")
        for needle in (
            'data-id="${esc(profile.id)}"',
            'data-item="${esc(item.id)}"',
            'data-read="${esc(item.id)}"',
            'data-run="${esc(run.id)}"',
            "encodeURIComponent(state.current.id)",
            "encodeURIComponent(run.id)",
        ):
            self.assertIn(needle, text)
        for raw in (
            'data-id="${profile.id}"',
            'data-item="${item.id}"',
            'data-read="${item.id}"',
            'data-run="${run.id}"',
        ):
            self.assertNotIn(raw, text)

    def test_project_inline_ids_use_data_attributes(self) -> None:
        text = read_frontend("projects.html")
        self.assertIn('data-unlink-kind="claim"', text)
        self.assertIn('data-unlink-target="${esc(c.claim_id)}"', text)
        self.assertIn('data-action-click="removeMember"', text)
        self.assertIn('data-arg="${esc(m.user_id)}"', text)
        self.assertNotIn('onclick="unlinkAsset(', text)
        self.assertNotIn('onclick="removeMember(\'', text)
        for needle in (
            "${esc(counts.claims)}",
            "${esc(counts.reviews)}",
            "${esc(counts.artifacts)}",
            "${esc(report.linked)}",
            "${esc(state.experiments.length)}",
            "${esc(state.runTotal)}",
            "${esc(state.h5Pending)}",
            "${esc(state.h5Overdue)}",
        ):
            self.assertIn(needle, text)

    def test_reviews_and_search_numeric_fields_are_escaped(self) -> None:
        reviews = read_frontend("reviews.html")
        for needle in (
            "${esc(index + 1)}",
            "${esc(index)}",
            "${esc(rows.length)}",
            "${esc(cls)}",
            "${esc(count)}",
            'renderMarkdownWithCitations(result.markdown || "", result.references || [])',
        ):
            self.assertIn(needle, reviews)
        search = read_frontend("search.html")
        self.assertIn("${esc(Number(row.score || 0).toFixed(3))}", search)
        packs = read_frontend("packs.html")
        self.assertIn("${esc(pack.term_count || 0)}", packs)

    # ------------------------------------------------------------------
    # Indirect HTML builders / helper functions
    # ------------------------------------------------------------------
    def test_markdown_renderer_escapes_before_adding_citation_html(self) -> None:
        text = read_frontend("reviews.html")
        self.assertIn("const escaped = esc(markdown);", text)
        self.assertIn("const html = escaped.replace(/\\[(\\d+)\\]/g,", text)
        self.assertIn('$("markdown").innerHTML = renderMarkdownWithCitations(', text)
        function_body = text.split("function renderMarkdownWithCitations", 1)[1].split(
            "function renderReview", 1
        )[0]
        self.assertNotIn("result.markdown", function_body)
        self.assertIn("return html;", function_body)

    def test_pdf_viewer_escapes_abstract_and_fulltext_fields(self) -> None:
        text = read_frontend("src/pdf_viewer.js")
        self.assertIn("function escapeHtml(value)", text)
        for needle in (
            "escapeHtml(data.title || paperId)",
            "escapeHtml(data.journal || '')",
            "escapeHtml(data.year || '')",
            "escapeHtml(data.abstract || '没有找到摘要内容。')",
            "escapeHtml(p.text)",
        ):
            self.assertIn(needle, text)
        for forbidden in (
            "' + (data.title || paperId) + '",
            "' + (data.abstract || '没有找到摘要内容。') + '",
            "' + p.text + '",
            "' + (data.journal || '') + '",
        ):
            self.assertNotIn(forbidden, text)

    def test_indirect_fragment_builders_escape_fields(self) -> None:
        annotations = read_frontend("annotations.html")
        for needle in ("esc(n.label)", "esc(n.x)", "esc(n.y)", "svg.innerHTML = lines + dots + labels;"):
            self.assertIn(needle, annotations)

        artifacts = read_frontend("artifacts.html")
        for needle in ("esc(reviewId)", "esc(id)", "evidence.map(esc).join", "bits.join(\"<br>\")"):
            self.assertIn(needle, artifacts)

        history = read_frontend("src/history_panel.js")
        for needle in (
            'href="/reviews.html?review_id=${encodeURIComponent(review.review_id)}"',
            "${escapeHtml(formatTime(review.created_at))}",
            "${escapeHtml(rate)}",
        ):
            self.assertIn(needle, history)
        self.assertNotIn("${formatTime(review.created_at)}", history)

        code = read_frontend("code.html")
        for needle in (
            "esc(item.name)",
            "esc(item.return_type)",
            "esc(item.evidence_excerpt)",
            "esc(item.path)",
            "esc(c.symbol_name)",
            "esc(body.answer)",
        ):
            self.assertIn(needle, code)

    def test_html_builder_helpers_escape_their_inputs(self) -> None:
        arbitration = read_frontend("arbitration.html")
        self.assertIn("const safeState = esc(state);", arbitration)
        self.assertIn("<span class=\"pill ${overdue ? \"overdue\" : safeState}\">", arbitration)
        for needle in (
            "esc(item.quote || \"（无引用）\")",
            "esc(item.paper_id || \"\")",
            "esc(item.relation || \"\")",
            "esc(item.rationale)",
        ):
            self.assertIn(needle, arbitration)
        self.assertIn("const value = Number(hours);", arbitration)
        self.assertIn("if (!Number.isFinite(value)) return \"age unknown\";", arbitration)

        claims = read_frontend("claims.html")
        for needle in (
            "esc(item.paper_id)",
            "esc(item.relation)",
            "esc(item.quote)",
            "esc(empty)",
        ):
            self.assertIn(needle, claims)

        artifacts = read_frontend("artifacts.html")
        self.assertIn(
            'function pill(value) { return `<span class="pill ${esc(value)}">${esc(value)}</span>`; }',
            artifacts,
        )

    def test_no_other_dom_html_sinks(self) -> None:
        for path in FRONTEND_FILES:
            rel = path.relative_to(FRONTEND).as_posix()
            text = path.read_text(encoding="utf-8")
            with self.subTest(file=rel):
                for pattern in (
                    r"\bdocument\.write\s*\(",
                    r"\binsertAdjacentHTML\s*\(",
                    r"\.outerHTML\s*=",
                    r"\beval\s*\(",
                    r"\bnew\s+Function\s*\(",
                    r"\bsrcdoc\s*=",
                ):
                    self.assertIsNone(re.search(pattern, text), f"{rel}: forbidden sink {pattern}")


if __name__ == "__main__":
    unittest.main()
