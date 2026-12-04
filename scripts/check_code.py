#!/usr/bin/env python3
"""Verify docstring, modularity, type, and syntax quality across repo code/scripts.

Purpose:
  Thin CLI entrypoint delegating Python AST, Bash, SystemVerilog, C/H, Ruff,
  and Mypy checks across `scripts/` and `systems/` to `lib.code_lint`.

Usage:
  python3 scripts/check_code.py
  python3 scripts/check_code.py --no-mypy
  python3 scripts/check_code.py systems/brain/rtl/oracle.sv

Outputs:
  Prints validated file counts or line-exact quality gate violations and exits 1 on failure.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from lib.cli import print_error_list
from lib.code_lint import (
    CWD_SOURCE_RE,
    MAX_FUNC_LINES,
    TOOLS_VERILATOR,
    check_python_file,
    collect_target_files,
    rtl_search_dirs,
    split_sh_code_and_comment,
)
from lib.code_lint import (
    check_rtl_or_c_file as _check_rtl_or_c_file,
)
from lib.code_lint import (
    check_shell_file as _check_shell_file,
)
from lib.code_lint import (
    run_checks as _run_checks,
)
from lib.code_lint import (
    run_mypy as _run_mypy,
)
from lib.code_lint import (
    run_ruff as _run_ruff,
)
from lib.paths import ROOT_DIR

__all__ = [
    "CWD_SOURCE_RE",
    "MAX_FUNC_LINES",
    "ROOT_DIR",
    "TOOLS_VERILATOR",
    "check_python_file",
    "check_rtl_or_c_file",
    "check_shell_file",
    "collect_target_files",
    "main",
    "rtl_search_dirs",
    "run_checks",
    "run_mypy",
    "run_ruff",
    "split_sh_code_and_comment",
]


def check_shell_file(path: Path, root_dir: Path) -> list[str]:
    """Validate `.sh` script using module `shutil.which` and `subprocess.run`."""
    return _check_shell_file(path, root_dir, which_fn=shutil.which, run_fn=subprocess.run)


def check_rtl_or_c_file(path: Path, root_dir: Path) -> list[str]:
    """Validate SV/C/header/ASM file using module `shutil.which` and `subprocess.run`."""
    return _check_rtl_or_c_file(path, root_dir, which_fn=shutil.which, run_fn=subprocess.run)


def run_ruff(py_files: list[Path], root_dir: Path) -> list[str]:
    """Run `ruff check` using module `shutil.which` and `subprocess.run`."""
    return _run_ruff(py_files, root_dir, which_fn=shutil.which, run_fn=subprocess.run)


def run_mypy(py_files: list[Path], root_dir: Path) -> list[str]:
    """Run `mypy` using module `shutil.which` and `subprocess.run`."""
    return _run_mypy(py_files, root_dir, which_fn=shutil.which, run_fn=subprocess.run)


def run_checks(
    root_dir: Path | None = None, explicit: list[str] | None = None, *, run_mypy: bool = True
) -> tuple[list[str], int]:
    """Run all language quality checks using module `shutil.which` and `subprocess.run`."""
    return _run_checks(
        ROOT_DIR if root_dir is None else root_dir,
        explicit,
        run_mypy_gate=run_mypy,
        which_fn=shutil.which,
        run_fn=subprocess.run,
        check_python_fn=check_python_file,
        check_shell_fn=check_shell_file,
        check_rtl_fn=check_rtl_or_c_file,
        run_ruff_fn=globals()["run_ruff"],
        run_mypy_fn=globals()["run_mypy"],
    )


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for repo-wide static code quality verification."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("files", nargs="*", help="Optional explicit source files to check.")
    parser.add_argument("--no-mypy", action="store_true", help="Skip mypy type-checking pass.")
    # Default `argv=None` to `[]` rather than `sys.argv[1:]` so direct in-process test calls ignore pytest flags.
    args = parser.parse_args([] if argv is None else argv)
    errors, count = run_checks(ROOT_DIR, args.files or None, run_mypy=not args.no_mypy)
    if errors:
        return print_error_list("Code quality gate FAILED:", errors)
    checks = "docstring, modularity, and lint" if args.no_mypy else "docstring, modularity, type, and lint"
    print(f"OK: Verified {count} code/script file(s) with 100% {checks} compliance.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
