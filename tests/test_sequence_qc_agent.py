"""Sequence QC agent tests."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from services.agents.builtin import build_agent_registry
from services.agents.builtin_agents.sequence_qc import SequenceQcAgent


class SequenceQcAgentTest(unittest.TestCase):
    def test_registered_in_builtin_registry(self):
        agent = build_agent_registry().get("sequence_qc")
        self.assertIsNotNone(agent)
        self.assertEqual(agent.manifest.version, "0.1.0")

    def test_fasta_qc(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "reads.fasta"
            path.write_text(
                ">s1\nACGT\n>s2\nGGNN\n>s3\nAAAA\n",
                encoding="utf-8",
            )
            with mock.patch.dict(os.environ, {"SCIPAL_SEQUENCE_QC_ROOT": tmp}):
                result = SequenceQcAgent().execute({"path": "reads.fasta"})
        self.assertEqual(result.status, "completed")
        self.assertEqual(result.actual["format"], "fasta")
        self.assertEqual(result.actual["sequences"], 3)
        self.assertEqual(result.actual["bases"], 12)
        self.assertEqual(result.actual["n_bases"], 2)
        self.assertAlmostEqual(result.actual["gc_fraction"], 0.333333)

    def test_fastq_qc(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "reads.fastq"
            path.write_text(
                "@r1\nACGT\n+\nIIII\n@r2\nGG\n+\n##\n",
                encoding="utf-8",
            )
            with mock.patch.dict(os.environ, {"SCIPAL_SEQUENCE_QC_ROOT": tmp}):
                result = SequenceQcAgent().execute({"path": "reads.fastq"})
        self.assertEqual(result.actual["format"], "fastq")
        self.assertEqual(result.actual["sequences"], 2)
        self.assertEqual(result.actual["bases"], 6)
        self.assertAlmostEqual(result.actual["gc_fraction"], 0.666667)

    def test_path_outside_root_is_rejected(self):
        with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as other:
            path = Path(other) / "reads.fasta"
            path.write_text(">s\nACGT\n", encoding="utf-8")
            with mock.patch.dict(os.environ, {"SCIPAL_SEQUENCE_QC_ROOT": root}):
                with self.assertRaisesRegex(ValueError, "inside SCIPAL_SEQUENCE_QC_ROOT"):
                    SequenceQcAgent().execute({"path": str(path)})


if __name__ == "__main__":
    unittest.main()
