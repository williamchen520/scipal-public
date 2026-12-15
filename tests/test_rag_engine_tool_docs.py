"""K2.2R: tool_docs instance parser and isolation."""

import unittest

from services.rag_engine.tool_docs import markdown_paragraphs, markdown_sections


class ToolDocsParserTest(unittest.TestCase):
    def test_sections_and_paragraphs(self):
        markdown = "# scanpy.pp.filter_cells\n\nFirst paragraph.\n\nSecond paragraph.\n\n## Details\n\nRange text.\n"
        self.assertEqual(len(markdown_sections(markdown)), 2)
        doc_id, paragraphs = markdown_paragraphs_from_text(markdown)
        self.assertTrue(doc_id.startswith("td_"))
        self.assertEqual(len(paragraphs), 3)
        self.assertIn("First paragraph", paragraphs[0]["text"])
        self.assertEqual(paragraphs[0]["section_level1"], "scanpy.pp.filter_cells")

    def test_markdown_paragraphs_is_stable(self):
        from pathlib import Path
        import tempfile
        with tempfile.TemporaryDirectory() as name:
            path = Path(name) / "doc.md"
            path.write_text("# A\n\nBody\n", encoding="utf-8")
            first = markdown_paragraphs(path, tool_id="scanpy", tool_version="1.0.0")
            second = markdown_paragraphs(path, tool_id="scanpy", tool_version="1.0.0")
        self.assertEqual(first[0], second[0])


def markdown_paragraphs_from_text(markdown):
    # Exercise the same parser without a temporary file by reusing a temp path.
    from pathlib import Path
    import tempfile
    with tempfile.TemporaryDirectory() as name:
        path = Path(name) / "doc.md"
        path.write_text(markdown, encoding="utf-8")
        return markdown_paragraphs(path, tool_id="scanpy", tool_version="1.0.0")


if __name__ == "__main__":
    unittest.main()
