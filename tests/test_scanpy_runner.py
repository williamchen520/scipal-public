"""S3.0: Scanpy contract and local file-checkpoint runner tests."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

from services.runtime.scanpy_runner import ScanpyLocalRunner, ScanpyRunCoordinator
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


class FakeRegistry:
    def __init__(self):
        self.steps = {
            'qc': {'step_id': 's_qc', 'node_id': 'qc', 'status': 'pending', 'gate_policy': 'review_after',
                   'gate_status': 'not_required', 'outputs': {}},
            'cluster': {'step_id': 's_cluster', 'node_id': 'cluster', 'status': 'pending',
                        'gate_policy': 'review_after', 'gate_status': 'not_required', 'outputs': {}},
        }
        self.checkpoints = []

    def initialize_steps(self, workspace_id, run_id, contract):
        return [dict(self.steps['qc']), dict(self.steps['cluster'])]

    def start_step(self, workspace_id, run_id, step_id):
        for step in self.steps.values():
            if step['step_id'] == step_id:
                step['status'] = 'running'

    def record_checkpoint(self, workspace_id, run_id, step_id, payload):
        for step in self.steps.values():
            if step['step_id'] == step_id:
                step['outputs'] = payload.get('outputs') or {}
                step['status'] = 'awaiting_approval' if step['gate_policy'] == 'review_after' else 'completed'
        self.checkpoints.append({'step_id': step_id, **payload})

    def list_checkpoints(self, workspace_id, run_id):
        return list(self.checkpoints)


class FakeRunner:
    def __init__(self):
        self.calls = []
        self.root = Path(tempfile.mkdtemp())

    def execute_step(self, step_id, input_path, params=None, data_path='', node_id=''):
        self.calls.append(step_id)
        output = self.root / f'{step_id}.h5ad'
        output.write_bytes(step_id.encode())
        return {
            'output_path': str(output),
            'output_sha256': 'sha256:abc',
            'artifact_refs': [{'artifact_id': step_id}],
            'metrics': {'step': step_id},
        }


class ScanpyCoordinatorTest(unittest.TestCase):
    def test_coordinator_stops_and_resumes_from_checkpoint(self):
        registry = FakeRegistry()
        runner = FakeRunner()
        coordinator = ScanpyRunCoordinator(runner, registry)
        first = coordinator.advance('ws', 'run_1', contract(), 'data.h5ad')
        self.assertEqual(first['status'], 'awaiting_approval')
        self.assertEqual(first['waiting_for'], 's_qc')
        self.assertEqual(runner.calls, ['s_qc'])
        registry.steps['qc']['status'] = 'completed'
        registry.steps['qc']['gate_status'] = 'approved'
        second = coordinator.advance('ws', 'run_1', contract(), 'data.h5ad')
        self.assertEqual(second['status'], 'awaiting_approval')
        self.assertEqual(second['waiting_for'], 's_cluster')
        self.assertEqual(runner.calls, ['s_qc', 's_cluster'])
        self.assertTrue(Path(second['results'][0]['result']['output_path']).exists())

    def test_approve_before_gate_blocks(self):
        registry = FakeRegistry()
        registry.steps['cluster']['gate_policy'] = 'approve_before'
        registry.steps['cluster']['gate_status'] = 'required'
        registry.steps['qc']['status'] = 'completed'
        registry.steps['qc']['outputs'] = {'checkpoint_path': 'data.h5ad'}
        runner = FakeRunner()
        result = ScanpyRunCoordinator(runner, registry).advance('ws', 'run_1', contract(), 'data.h5ad')
        self.assertEqual(result['status'], 'awaiting_approval')
        self.assertEqual(result['waiting_for'], 's_cluster')
        self.assertEqual(runner.calls, [])


if __name__ == '__main__':
    unittest.main()
