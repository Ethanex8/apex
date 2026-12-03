"""Pytest bootstrap exposing `systems/brain/sim` and `systems/brain/tb` on `sys.path`.

Purpose:
  Allow pure-Python unit test suites in `systems/brain/tb/` to import `isa`,
  `bus`, `csrs`, and `oracle` directly without repeating per-file `sys.path`
  insertion boilerplate.

Usage:
  Loaded automatically by `pytest` when running `systems/brain/tb/test_*.py`.

Invariants:
  - Prepends resolved `systems/brain/sim` and `systems/brain/tb` directories once
    so imports remain CWD-independent regardless of invocation directory.
"""

from __future__ import annotations

import sys
from pathlib import Path

TB_DIR = Path(__file__).resolve().parent
SIM_DIR = TB_DIR.parent / "sim"

for _path_entry in (str(SIM_DIR), str(TB_DIR)):
    if _path_entry not in sys.path:
        sys.path.insert(0, _path_entry)
