# -*- coding: utf-8 -*-
"""Validator CLI entry point for Q12-SPEC-TOOLING-ROUND1."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rules import main

if __name__ == "__main__":
    raise SystemExit(main())
