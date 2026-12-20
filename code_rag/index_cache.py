"""C11 content-addressed parse and Code Intelligence caches."""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Callable

from code_rag.code_intelligence import CodeIntelligence

SKIP_PARTS = {".git", "__pycache__", "node_modules", ".venv", "venv", "build", "dist"}


def file_fingerprint(root: str | Path) -> str:
    root = Path(root).resolve()
    entries = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or any(part in SKIP_PARTS for part in path.relative_to(root).parts):
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        entries.append((path.relative_to(root).as_posix(), digest))
    raw = "|".join(f"{path}:{digest}" for path, digest in entries)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class ParseCache:
    def __init__(self) -> None:
        self._entries: dict[tuple[str, str, str], Any] = {}
        self.hits = 0
        self.misses = 0

    def parse(
        self, language: str, path: str, text: str,
        parser: Callable[[str, str], Any],
    ) -> Any:
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        key = (language, path, digest)
        if key in self._entries:
            self.hits += 1
            return self._entries[key]
        self.misses += 1
        value = parser(text, path)
        self._entries[key] = value
        return value


class CodeIntelligenceCache:
    def __init__(self) -> None:
        self.parse_cache = ParseCache()
        self._items: dict[tuple[str, str, str, str, str], CodeIntelligence] = {}
        self._contexts: dict[tuple[Any, ...], dict[str, Any]] = {}

    def get(
        self, root: str | Path, *, language: str = "auto",
        snapshot_id: str = "", commit: str = "",
    ) -> CodeIntelligence:
        root = Path(root).resolve()
        key = (str(root), file_fingerprint(root), language, snapshot_id, commit)
        if key not in self._items:
            self._items[key] = CodeIntelligence(
                root, language=language, snapshot_id=snapshot_id, commit=commit,
                parse_cache=self.parse_cache,
            )
        return self._items[key]

    def context(
        self, tools: CodeIntelligence, symbols: list[str] | tuple[str, ...],
        budget_tokens: int = 800, max_chars: int = 3000,
    ) -> dict[str, Any]:
        names = tuple(str(name) for name in symbols)
        key = (
            tools.profile.snapshot_id, tools.profile.profile_digest,
            names, int(budget_tokens), int(max_chars),
        )
        if key not in self._contexts:
            self._contexts[key] = tools.compose_context(
                names, budget_tokens=budget_tokens, max_chars=max_chars,
            )
        return self._contexts[key]

    def invalidate(self, root: str | Path | None = None) -> int:
        if root is None:
            count = len(self._items) + len(self._contexts)
            self._items.clear()
            self._contexts.clear()
            self.parse_cache = ParseCache()
            return count
        target = str(Path(root).resolve())
        before = len(self._items)
        self._items = {key: value for key, value in self._items.items() if key[0] != target}
        self._contexts.clear()
        return before - len(self._items)
