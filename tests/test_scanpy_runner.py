"""S3.0: Scanpy contract and local file-checkpoint runner tests."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

from services.runtime.scanpy_runner import ScanpyLocalRunner
from services.runtime.scanpy_workflow import pbmc3k_contract
from services.runtime.bio_workflow import validate_contract


FAKE = r"""
import argparse, json
from pathlib import Path
parser = argparse.ArgumentParser()
parser.add_argument('--step'); parser.add_argument('--input', default=''); parser.add_argument('--data-path', default='')
parser.add_argument('--output'); parser.add_argument('--metrics'); parser.add_argument('--params', default='{}')
args = parser.parse_args()
Path(args.output).write_bytes((args.step + ':').encode())
Path(args.metrics).write_text(json.dumps({'step': args.step, 'after': {'n_obs': 1, 'n_vars': 1}}), encoding='utf-8')
"""


def contract():
    nodes = [
        {'node_id': 'qc', 'code_release_id': 'x', 'code_digest': 'sha256:x', 'entrypoint': 'x',
         'params_schema': {}, 'params': {}, 'gate_policy': 'review_after', 'checkpoint': True},
        {'node_id': 'cluster', 'code_release_id': 'x', 'code_digest': 'sha256:x', 'entrypoint': 'x',
         'params_schema': {}, 'params': {}, 'gate_policy': 'review_after', 'checkpoint': True},
    ]
    return {'mode': 'stepwise', 'nodes': nodes, 'edges': [{'from': 'qc', 'to': 'cluster'}]}


class ScanpyRunnerTest(unittest.TestCase):
    def test_pbmc3k_contract(self):
        value = validate_contract(pbmc3k_contract())
        ids = [node['node_id'] for node in value['nodes']]
        self.assertEqual(ids[0], 'load')
        self.assertEqual(ids[-1], 'markers')
        gates = {node['node_id']: node['gate_policy'] for node in value['nodes']}
        self.assertEqual(gates['qc'], 'review_after')
        self.assertEqual(gates['cluster'], 'review_after')
        self.assertTrue(all(node['code_digest'] for node in value['nodes']))

    def test_run_contract_stops_at_review_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            script = root / 'fake_step.py'
            script.write_text(FAKE, encoding='utf-8')
            data = root / 'input.h5ad'
            data.write_bytes(b'raw')
            runner = ScanpyLocalRunner(sys.executable, script, root / 'work')
            first = runner.run_contract(contract(), data)
            self.assertEqual(first['status'], 'awaiting_approval')
            self.assertEqual(first['waiting_for'], 'qc')
            self.assertEqual(len(first['results']), 1)
            second = runner.run_contract(contract(), data, approved_nodes={'qc'})
            self.assertEqual(second['waiting_for'], 'cluster')
            self.assertEqual(len(second['results']), 2)
            done = runner.run_contract(contract(), data, approved_nodes={'qc', 'cluster'})
            self.assertEqual(done['status'], 'completed')
            self.assertEqual(len(done['results']), 2)
            self.assertTrue(Path(done['output_path']).exists())


if __name__ == '__main__':
    unittest.main()
