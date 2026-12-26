"""Small in-memory connection for context builder tests."""

from __future__ import annotations


class _Result:
    def __init__(self, rows):
        self._rows = list(rows)

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return self._rows


class ContextReadConnection:
    def __init__(self, *, sections, paragraphs, sentences):
        self.sections = {row["section_id"]: dict(row) for row in sections}
        self.paragraphs = [dict(row) for row in paragraphs]
        self.sentences = [dict(row) for row in sentences]

    def close(self):
        return None

    def _section_path(self, section_id):
        titles = []
        current = self.sections.get(section_id)
        while current:
            titles.append(current["title"])
            parent_id = current.get("parent_id")
            current = self.sections.get(parent_id) if parent_id else None
        return [(title,) for title in reversed(titles)]

    def _row(self, row):
        paragraph = next(
            (item for item in self.paragraphs if item["para_id"] == row["para_id"]),
            {},
        )
        result = dict(paragraph)
        result.update(row)
        return result

    def execute(self, sql, params=()):
        text = " ".join(sql.split())
        values = tuple(params or ())
        if "WITH RECURSIVE anc" in text:
            return _Result(self._section_path(values[0]))
        if "LEFT JOIN sections s" in text:
            row = next(
                (item for item in self.paragraphs if item["para_id"] == values[0]),
                None,
            )
            if not row:
                return _Result([])
            section = self.sections.get(row.get("section_id"), {})
            return _Result(
                [
                    {
                        **row,
                        "path": section.get("path", ""),
                        "title": section.get("title", ""),
                    }
                ]
            )
        if "FROM paragraphs WHERE para_id = %s" in text:
            rows = [item for item in self.paragraphs if item["para_id"] == values[0]]
            return _Result(rows)
        if "FROM paragraphs WHERE paper_id = %s AND section_id = %s" in text:
            rows = [
                item
                for item in self.paragraphs
                if item["paper_id"] == values[0] and item.get("section_id") == values[1]
            ]
            rows.sort(key=lambda item: item.get("sequence", 0))
            return _Result(rows)
        if "FROM paragraphs WHERE paper_id = %s AND sequence BETWEEN %s AND %s" in text:
            rows = [
                item
                for item in self.paragraphs
                if item["paper_id"] == values[0]
                and values[1] <= item.get("sequence", 0) <= values[2]
            ]
            rows.sort(key=lambda item: item.get("sequence", 0))
            return _Result(rows)
        if "FROM paragraphs WHERE section_id = %s AND para_id != %s" in text:
            rows = [
                item
                for item in self.paragraphs
                if item.get("section_id") == values[0] and item["para_id"] != values[1]
            ]
            rows.sort(
                key=lambda item: (
                    abs((item.get("sequence") or 0) - values[2]),
                    item.get("sequence") or 0,
                )
            )
            rows = rows[: max(0, values[3])]
            return _Result(
                [
                    {
                        key: item.get(key)
                        for key in ("para_id", "text", "sequence", "page")
                    }
                    for item in rows
                ]
            )
        if "FROM paragraphs WHERE section_id = %s ORDER BY sequence" in text:
            rows = [
                item
                for item in self.paragraphs
                if item.get("section_id") == values[0]
            ]
            rows.sort(key=lambda item: item.get("sequence", 0))
            return _Result(
                [
                    {
                        key: item.get(key)
                        for key in ("para_id", "text", "sequence", "page")
                    }
                    for item in rows
                ]
            )
        if "FROM sentences WHERE para_id = %s ORDER BY sequence" in text:
            rows = [item for item in self.sentences if item["para_id"] == values[0]]
            rows.sort(key=lambda item: item.get("sequence", 0))
            return _Result(rows)
        raise AssertionError(f"unsupported context query: {text}")
