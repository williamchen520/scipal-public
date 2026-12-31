"""Explicit environment-gated tests.

Environment-dependent tests are marked as skipped (not hidden) when their
condition is false, so default test output reports the real skipped count.
"""
from __future__ import annotations

import unittest


def env_gated(condition, reason="environment not available"):
    if condition:
        return lambda value: value
    return unittest.skipUnless(False, reason)
