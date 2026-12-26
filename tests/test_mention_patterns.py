"""Figure/table mention pattern tests."""

from __future__ import annotations

import unittest

from build_db.mention_patterns import (
    caption_number,
    figure_mentions,
    table_mentions,
)


class MentionPatternTests(unittest.TestCase):
    def test_basic_figure(self) -> None:
        self.assertEqual([n for n, _ in figure_mentions("shown in Fig. 3.")], ["3"])
        self.assertEqual([n for n, _ in figure_mentions("(Figure 2)")], ["2"])
        self.assertEqual([n for n, _ in figure_mentions("Figure 3A")], ["3A"])

    def test_multi_and_range(self) -> None:
        self.assertEqual(
            [n for n, _ in figure_mentions("(Figs. 2, 3)")], ["2", "3"]
        )
        self.assertEqual(
            [n for n, _ in figure_mentions("Figs. 2 and 3 show")], ["2", "3"]
        )
        self.assertEqual(
            [n for n, _ in figure_mentions("Figs. 2-4 show")], ["2", "3", "4"]
        )

    def test_supplementary_excluded(self) -> None:
        self.assertEqual(figure_mentions("online supplementary Figure 3"), [])
        self.assertEqual(figure_mentions("Extended Data Fig. 2"), [])
        self.assertEqual(figure_mentions("Supplementary Table 1"), [])
        self.assertEqual(
            [n for n, _ in figure_mentions("main Fig. 3")], ["3"]
        )

    def test_tables_and_chinese(self) -> None:
        self.assertEqual([n for n, _ in table_mentions("Table 2 lists")], ["2"])
        self.assertEqual([n for n, _ in table_mentions("Tables 1 and 2")], ["1", "2"])
        self.assertEqual([n for n, _ in figure_mentions("如图 2 所示")], ["2"])
        self.assertEqual([n for n, _ in table_mentions("见表 3")], ["3"])

    def test_caption_number(self) -> None:
        self.assertEqual(caption_number("Fig. 2. Profiling of ctDNA"), "2")
        self.assertEqual(caption_number("Figure 10 | Results"), "10")
        self.assertIsNone(caption_number("no number here"))



if __name__ == "__main__":
    unittest.main()
