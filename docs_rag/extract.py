"""Text extraction for the independent docs RAG sources."""

from __future__ import annotations

import re
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader

SUPPORTED_SUFFIXES = {".md", ".pdf", ".html", ".htm"}


class _HtmlText(HTMLParser):
    _SKIP = {"script", "style", "noscript", "svg", "template"}
    _BLOCK = {
        "p", "div", "section", "article", "main", "header", "footer",
        "nav", "blockquote", "pre", "ul", "ol", "li", "tr", "table",
        "h1", "h2", "h3", "h4", "h5", "h6",
    }

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.title = ""
        self._title: list[str] = []
        self._skip = 0
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag == "title":
            self._in_title = True
            return
        if tag in self._SKIP:
            self._skip += 1
            return
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self.parts.append("\n\n" + "#" * int(tag[1]) + " ")
        elif tag == "li":
            self.parts.append("\n- ")
        elif tag == "br":
            self.parts.append("\n")
        elif tag in self._BLOCK:
            self.parts.append("\n\n")

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "title":
            self._in_title = False
            self.title = " ".join("".join(self._title).split())
            return
        if tag in self._SKIP and self._skip:
            self._skip -= 1
            return
        if tag in self._BLOCK:
            self.parts.append("\n\n")

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self._title.append(data)
            return
        if not self._skip:
            self.parts.append(data)

    def text(self) -> str:
        value = "".join(self.parts)
        value = re.sub(r"[ \t]+", " ", value)
        value = re.sub(r" *\n *", "\n", value)
        value = re.sub(r"\n{3,}", "\n\n", value)
        return value.strip()


def extract_html(html: str) -> tuple[str, str]:
    parser = _HtmlText()
    parser.feed(html)
    parser.close()
    return parser.title, parser.text()


def extract_pdf_bytes(data: bytes) -> str:
    reader = PdfReader(BytesIO(data))
    pages = [page.extract_text() or "" for page in reader.pages]
    return re.sub(r"\n{3,}", "\n\n", "\n\n".join(pages)).strip()


def extract_pdf(path: Path) -> str:
    return extract_pdf_bytes(path.read_bytes())


def extract_document(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".md":
        return path.read_text(encoding="utf-8", errors="ignore")
    if suffix == ".pdf":
        return extract_pdf(path)
    if suffix in {".html", ".htm"}:
        _title, text = extract_html(path.read_text(encoding="utf-8", errors="ignore"))
        return text
    raise ValueError(f"unsupported docs source: {path.suffix}")


def fetch_url(url: str, *, timeout: float = 20.0) -> tuple[str, str]:
    import requests

    response = requests.get(
        url,
        timeout=timeout,
        headers={"User-Agent": "SciPal docs RAG"},
    )
    response.raise_for_status()
    content_type = str(response.headers.get("content-type") or "").lower()
    if "pdf" in content_type:
        return url, extract_pdf_bytes(response.content)
    _html_title, text = extract_html(response.text)
    return _html_title or url, text


def summary_from_text(text: str, fallback: str = "") -> tuple[str, str]:
    title = fallback
    summary = ""
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("#") and len(line) > 2:
            if not title:
                title = line.lstrip("#").strip()
            continue
        if line.startswith(("```", "|", ">", "<!--")):
            continue
        line = re.sub(r"[*_`\[\]]", "", line)
        summary = re.sub(r"\s+", " ", line).strip()
        if summary:
            break
    return title, summary[:140]
