"""Production worker plugin_run + audit_sink wiring tests."""

from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest import mock

from services.governance.audit import new_event
from services.scheduler import worker


class PluginRunWorkerTest(unittest.TestCase):
    def test_worker_delegates_to_plugin_runner_with_audit_sink(self):
        run = SimpleNamespace(
            plugin_id="echo", run_id="run_plugin_1", output={"echo": "hi", "length": 2},
        )
        with mock.patch.object(worker, "PluginRegistry"), \
             mock.patch.object(worker, "PluginRunner") as runner_cls:
            runner_cls.return_value.run.return_value = run
            result = worker.execute_plugin_run(
                {"plugin_id": "echo", "input": {"text": "hi"}},
                task_id="task_1", run_id="run_1",
            )
            runner_cls.return_value.run.assert_called_once()
            call = runner_cls.return_value.run.call_args
            self.assertEqual(call.args[0], "echo")
            self.assertEqual(call.args[1], {"text": "hi"})
            self.assertEqual(call.kwargs["task_id"], "task_1")
            self.assertEqual(call.kwargs["correlation_id"], "run_1")
            sink = runner_cls.call_args.kwargs["audit_sink"]
            event = new_event(
                workspace_id="default", aggregate_type="plugin",
                aggregate_id="echo", action="plugin.run", result="succeeded",
                actor_id="plugin", plugin_id="echo", run_id="run_plugin_1",
            )
            with mock.patch.object(worker, "core_connection") as core, \
                 mock.patch.object(worker, "append_audit") as append:
                sink(event)
        self.assertEqual(result["kind"], "plugin_run")
        self.assertEqual(result["run_id"], "run_plugin_1")
        append.assert_called_once()
        self.assertEqual(append.call_args.args[1].workspace_id, "ws_default")
        core.return_value.__enter__.return_value.commit.assert_called_once()

    def test_plugin_run_requires_plugin_id(self):
        with self.assertRaises(ValueError):
            worker.execute_plugin_run({}, task_id="task_1")


if __name__ == "__main__":
    unittest.main()
