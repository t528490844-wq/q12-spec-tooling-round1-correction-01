# -*- coding: utf-8 -*-
"""Compatibility shim: delegates to correction_core unified ledger.

Changed for Q12-SPEC-TOOLING-ROUND1-CORRECTION-01: every write now passes through
the realpath/junction boundary check and the unified write-target ledger.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from correction_core import (ROOT, directory_state, json_dumps, log_read, log_write,
                             mkdir, resolve, sha, write_json, write_text)

__all__ = ["ROOT", "directory_state", "json_dumps", "log_read", "log_write",
           "mkdir", "resolve", "sha", "write_json", "write_text"]
