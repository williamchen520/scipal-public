"""DOS-02: synchronous LLM calls share a bounded concurrency gate."""

from __future__ import annotations

import unittest
from unittest import mock

from services.runtime import llm_gate


class LLMGateTests(unittest.TestCase):
    def test_busy_raises(self) -> None:
        with mock.patch.object(llm_gate._SLOTS, "acquire", return_value=False):
            with self.assertRaises(llm_gate.LLMBusy):
                with llm_gate.llm_slot():
                    pass

    def test_slot_releases_on_exception(self) -> None:
        with mock.patch.object(llm_gate._SLOTS, "acquire", return_value=True) as acquire:
            with mock.patch.object(llm_gate._SLOTS, "release") as release:
                with self.assertRaises(RuntimeError):
                    with llm_gate.llm_slot():
                        raise RuntimeError("boom")
        acquire.assert_called_once()
        release.assert_called_once()


if __name__ == "__main__":
    unittest.main()
