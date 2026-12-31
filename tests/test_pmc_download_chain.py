"""B2 PMC download chain: imports, path boundaries, and batch flush."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from scripts.data_collection.download_pmc_xml import PMCXMLDownloader
from scripts.download_pmc_xml import PMCXMLDownloader as LegacyPMCXMLDownloader
from services.search.ingest import IngestService
from services.search import online_downloader
from services.security.path_guard import PathGuardError


class PmcDownloadChainTests(unittest.TestCase):
    def test_online_downloader_uses_canonical_downloader_import(self) -> None:
        root = Path(__file__).resolve().parent.parent
        script_dirs = {
            (root / "scripts").resolve(),
            (root / "scripts" / "data_collection").resolve(),
        }
        original_path = list(sys.path)
        sys.path[:] = [
            entry for entry in original_path
            if not entry or Path(entry).resolve() not in script_dirs
        ]
        try:
            with tempfile.TemporaryDirectory() as tmp, mock.patch.object(
                online_downloader, "XML_OUTPUT_DIR", tmp
            ):
                downloader = online_downloader.OnlineDownloader(
                    verbose=False
                )._get_pmc_downloader()
            self.assertEqual(
                downloader.__class__.__module__,
                "services.search.pmc_downloader",
            )
        finally:
            sys.path[:] = original_path

    def test_create_task_rejects_path_traversal_pmcids(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(
            online_downloader.DownloadTaskManager,
            "PERSIST_FILE",
            Path(tmp) / "tasks.json",
        ):
            manager = online_downloader.DownloadTaskManager()
            for bad in ("PMC123/../../x", "../x", "PMC"):
                with self.assertRaises(ValueError):
                    manager.create_task([bad])

    def test_import_batch_flushes_papers_without_recursion(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            xml_file = Path(tmp) / "PMC123.xml"
            xml_file.write_text("<article />", encoding="utf-8")
            task = online_downloader.DownloadTask("t1", ["PMC123"])
            task.new_paper_ids = ["PMC123"]
            parsed = {
                "title": "A paper",
                "abstract": "Abstract",
                "authors": "A. Author",
                "journal": "Journal",
                "year": 2026,
                "doi": "10.1/example",
                "paragraphs": [
                    {"section": "Introduction", "text": "Some text.", "sequence": 1}
                ],
            }
            with mock.patch.object(
                online_downloader, "XML_OUTPUT_DIR", tmp
            ), mock.patch.object(
                online_downloader.paper_pg_writes, "enabled", return_value=True
            ), mock.patch.object(
                online_downloader.paper_pg_writes, "write_papers_batch"
            ) as write_batch, mock.patch(
                "build_db.pg_v2_import_xml.parse_jats_xml",
                return_value=parsed,
            ):
                online_downloader.OnlineDownloader(
                    verbose=False
                )._import_new_papers(task)
        write_batch.assert_called_once()
        papers, children = write_batch.call_args.args
        self.assertEqual(len(papers), 1)
        self.assertEqual(len(children), 1)
        self.assertEqual(children[0][0], papers[0]["paper_id"])
        self.assertEqual(task.imported, 1)

    def test_ingest_default_download_uses_canonical_downloader_and_path_guard(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            service = object.__new__(IngestService)
            service.xml_dir = Path(tmp)
            with mock.patch(
                "services.search.pmc_downloader.PMCXMLDownloader"
            ) as downloader_cls:
                downloader = downloader_cls.return_value
                downloader.download_xml.return_value = True
                target = service._default_download("PMC123")
            self.assertEqual(target, (Path(tmp) / "PMC123.xml").resolve())
            downloader_cls.assert_called_once_with(
                output_dir=str(Path(tmp)),
                verbose=False,
            )
            downloader.download_xml.assert_called_once_with("PMC123")
            with self.assertRaises(PathGuardError):
                service._default_download("../x")

    def test_data_collection_downloader_rejects_unsafe_pmcid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            downloader = PMCXMLDownloader(output_dir=tmp, verbose=False)
            downloader.filter_no_fulltext = False
            response = SimpleNamespace(
                text="<article><body>" + ("x" * 1200) + "</body></article>",
                headers={"Content-Type": "application/xml"},
            )
            with mock.patch.object(downloader, "_request", return_value=response):
                self.assertTrue(downloader.download_xml("PMC123"))
                self.assertFalse(downloader.download_xml("PMC123/../../x"))
            self.assertTrue((Path(tmp) / "PMC123.xml").exists())
            self.assertFalse((Path(tmp).parent / "x.xml").exists())

    def test_legacy_downloader_rejects_unsafe_pmcid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            downloader = LegacyPMCXMLDownloader(output_dir=tmp, verbose=False)
            response = SimpleNamespace(
                content=b"<article><body>" + (b"x" * 1200) + b"</body></article>"
            )
            with mock.patch.object(downloader, "_request", return_value=response):
                self.assertTrue(downloader.download_xml("PMC456"))
                self.assertFalse(downloader.download_xml("PMC456/../../x"))
            self.assertTrue((Path(tmp) / "PMC456.xml").exists())
            self.assertFalse((Path(tmp).parent / "x.xml").exists())


if __name__ == "__main__":
    unittest.main()
