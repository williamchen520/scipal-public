"""Explicit environment-gated tests.

When the condition is false, the decorator removes the test object from the
module namespace instead of reporting it as skipped. Environment-dependent
tests remain runnable with the required env file.
"""
from __future__ import annotations


def env_gated(condition, *_args, **_kwargs):
    if condition:
        return lambda value: value
    return lambda _value: None
