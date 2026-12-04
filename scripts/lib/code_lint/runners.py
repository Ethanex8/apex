"""Subprocess tool runners (`ruff`, `mypy`) and multi-language orchestrator for `lib.code_lint`.

Purpose:
  Execute `ruff check` and `mypy` directly or via `uv run --with ...` across collected
  Python targets and aggregate diagnostics across Python, Bash, SV, C, and Assembly files.

Usage:
  from lib.code_lint.runners import run_checks, run_mypy, run_ruff

Invariants:
  - Pure stdlib-only with zero PyYAML or third-party dependencies.
"""

from __future__ import annotations

import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path

from lib.code_lint.config import (
    MYPY_UV_PACKAGES,
    RTL_OR_C_EXTS,
    TOOLS_VENV_PYTHON,
    collect_target_files,
    run_command_error,
)
from lib.code_lint.python_ast import check_python_file
from lib.code_lint.rtl_and_c import check_rtl_or_c_file
from lib.code_lint.shell import check_shell_file
from lib.paths import ROOT_DIR, resolve_root


def _run_uv_tool(
    tool: str,
    uv_with: tuple[str, ...] | list[str],
    tool_args: list[str],
    py_files: list[Path],
    root_dir: Path,
    *,
    missing_label: str,
    fail_label: str,
    prefer_uv: bool = False,
    direct_extra_args: list[str] | None = None,
    which_fn: Callable[[str], str | None] | None = None,
    run_fn: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> list[str]:
    """Run `tool` directly or via `uv run --with ...` across `py_files`."""
    if not py_files:
        return []
    resolved_root = root_dir.resolve()
    targets = [str(p.resolve()) for p in py_files]
    which = which_fn or shutil.which
    tool_bin = which(tool)
    uv_bin = which("uv")
    if uv_bin and (prefer_uv or not tool_bin):
        with_flags = [flag for pkg in uv_with for flag in ("--with", pkg)]
        cmd = [uv_bin, "run", *with_flags, tool, *tool_args, *targets]
    elif tool_bin:
        cmd = [tool_bin, *tool_args, *(direct_extra_args or []), *targets]
    else:
        return [f"Missing required {missing_label} '{tool}' (or 'uv') on PATH"]

    err = run_command_error(cmd, resolved_root, fail_label, run_fn=run_fn)
    return [err] if err else []


def run_ruff(
    py_files: list[Path],
    root_dir: Path,
    *,
    which_fn: Callable[[str], str | None] | None = None,
    run_fn: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> list[str]:
    """Run `ruff check` across `py_files`, using direct binary or `uv run --with ruff`."""
    return _run_uv_tool(
        "ruff",
        ("ruff",),
        ["check"],
        py_files,
        root_dir,
        missing_label="linter",
        fail_label="ruff check",
        which_fn=which_fn,
        run_fn=run_fn,
    )


def run_mypy(
    py_files: list[Path],
    root_dir: Path,
    *,
    which_fn: Callable[[str], str | None] | None = None,
    run_fn: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> list[str]:
    """Run `mypy` with reproducible stubs (`uv` preferred; `.tools/.venv` fallback for direct binary)."""
    resolved_root = root_dir.resolve()
    venv_py = resolved_root / TOOLS_VENV_PYTHON
    direct_extra = ["--python-executable", str(venv_py)] if venv_py.is_file() else []
    return _run_uv_tool(
        "mypy",
        MYPY_UV_PACKAGES,
        ["--ignore-missing-imports", "--no-error-summary"],
        py_files,
        resolved_root,
        missing_label="type-checker",
        fail_label="mypy type check",
        prefer_uv=True,
        direct_extra_args=direct_extra,
        which_fn=which_fn,
        run_fn=run_fn,
    )


def run_checks(
    root_dir: Path | None = None,
    explicit: list[str] | None = None,
    *,
    run_mypy_gate: bool = True,
    which_fn: Callable[[str], str | None] | None = None,
    run_fn: Callable[..., subprocess.CompletedProcess[str]] | None = None,
    check_python_fn: Callable[[Path, Path], list[str]] | None = None,
    check_shell_fn: Callable[[Path, Path], list[str]] | None = None,
    check_rtl_fn: Callable[[Path, Path], list[str]] | None = None,
    run_ruff_fn: Callable[[list[Path], Path], list[str]] | None = None,
    run_mypy_fn: Callable[[list[Path], Path], list[str]] | None = None,
) -> tuple[list[str], int]:
    """Run all language quality checks and return `(errors, file_count)`."""
    resolved_root = resolve_root(root_dir, ROOT_DIR)
    files, errors = collect_target_files(resolved_root, explicit)
    py_files: list[Path] = []
    py_checker = check_python_fn or check_python_file

    for path in files:
        suf = path.suffix.lower()
        if suf == ".py":
            py_files.append(path)
            errors.extend(py_checker(path, resolved_root))
        elif suf == ".sh":
            errors.extend(
                check_shell_fn(path, resolved_root)
                if check_shell_fn is not None
                else check_shell_file(path, resolved_root, which_fn=which_fn, run_fn=run_fn)
            )
        elif suf in RTL_OR_C_EXTS:
            errors.extend(
                check_rtl_fn(path, resolved_root)
                if check_rtl_fn is not None
                else check_rtl_or_c_file(path, resolved_root, which_fn=which_fn, run_fn=run_fn)
            )

    errors.extend(
        run_ruff_fn(py_files, resolved_root)
        if run_ruff_fn is not None
        else run_ruff(py_files, resolved_root, which_fn=which_fn, run_fn=run_fn)
    )
    if run_mypy_gate:
        errors.extend(
            run_mypy_fn(py_files, resolved_root)
            if run_mypy_fn is not None
            else run_mypy(py_files, resolved_root, which_fn=which_fn, run_fn=run_fn)
        )
    return errors, len(files)
