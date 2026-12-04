"""Public exports for repository multi-language static code-quality gates.

Purpose:
  Expose typed public linters, AST checkers, shell comment splitters, and RTL
  directory resolvers cleanly to `scripts/check_code.py` and tests.

Usage:
  from lib.code_lint import check_python_file, check_rtl_or_c_file, check_shell_file, run_checks

Invariants:
  - Pure stdlib-only with zero PyYAML or third-party dependencies.
"""

from __future__ import annotations

from lib.code_lint.config import (
    CWD_SOURCE_RE,
    MAX_FUNC_LINES,
    TOOLS_VERILATOR,
    collect_target_files,
)
from lib.code_lint.python_ast import check_python_file
from lib.code_lint.rtl_and_c import check_rtl_or_c_file, rtl_search_dirs
from lib.code_lint.runners import run_checks, run_mypy, run_ruff
from lib.code_lint.shell import check_shell_file, split_sh_code_and_comment

__all__ = [
    "CWD_SOURCE_RE",
    "MAX_FUNC_LINES",
    "TOOLS_VERILATOR",
    "check_python_file",
    "check_rtl_or_c_file",
    "check_shell_file",
    "collect_target_files",
    "rtl_search_dirs",
    "run_checks",
    "run_mypy",
    "run_ruff",
    "split_sh_code_and_comment",
]
