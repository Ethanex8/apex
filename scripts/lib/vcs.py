"""Version-control, executable lookup, CLI execution, and diff hunk utilities.

Purpose:
  Centralize `owner/repo` validation, fail-fast `PATH` binary checks, subprocess
  CLI execution with timeout/error normalization, unified diff `@@` span parsing,
  and `.git`-guarded changed/untracked file queries.

Usage:
  from lib.vcs import parse_hunk_new_span, run_cli, run_git, validate_repo_slug

Invariants:
  - Never shells out to `git` inside directories lacking `.git` so temp test fixtures stay isolated.
  - Subprocess wrappers accept injectable `which_fn` / `run_fn` callbacks for unit tests.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from collections.abc import Callable, Sequence
from pathlib import Path

REPO_SLUG_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
DIFF_HUNK_RE = re.compile(
    r"^@@\s+-\d+(?:,\d+)?\s+\+(?P<new_start>\d+)(?:,(?P<new_count>\d+))?\s+@@"
)


def validate_repo_slug(repo: str) -> str:
    """Validate and normalize an `owner/repo` GitHub slug."""
    cleaned = repo.strip()
    if not REPO_SLUG_RE.match(cleaned):
        raise ValueError(f"Invalid --repo '{repo}' (expected owner/repo)")
    owner, name = cleaned.split("/", 1)
    if owner in {".", ".."} or name in {".", ".."}:
        raise ValueError(f"Invalid --repo '{repo}' (expected owner/repo)")
    return cleaned


def require_executable(
    name: str,
    *,
    error_message: str | None = None,
    which_fn: Callable[[str], str | None] | None = None,
) -> str:
    """Return resolved executable path for `name` or raise `RuntimeError`."""
    resolved = (which_fn or shutil.which)(name)
    if not resolved:
        raise RuntimeError(error_message or f"Missing required '{name}' on PATH")
    return resolved


def parse_hunk_new_span(hunk_header: str) -> tuple[int, int] | None:
    """Return `(new_start, new_count)` from a unified diff `@@ ... @@` header, or `None`."""
    hm = DIFF_HUNK_RE.match(hunk_header)
    if not hm:
        return None
    start = int(hm.group("new_start"))
    raw_count = hm.group("new_count")
    # Unified diff headers omit `,count` when a hunk affects exactly 1 line.
    count = int(raw_count) if raw_count is not None else 1
    return start, count


def run_cli(
    tool: str,
    args: Sequence[str],
    *,
    timeout_s: float | None = None,
    error_context: str,
    which_fn: Callable[[str], str | None] | None = None,
    run_fn: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> str:
    """Resolve `tool` via `which_fn`, run `<tool> <args...>`, and return stdout or raise `RuntimeError`."""
    exe_bin = require_executable(
        tool, error_message=f"Missing required '{tool}' CLI on PATH", which_fn=which_fn
    )
    run = run_fn or subprocess.run
    try:
        if timeout_s is None:
            proc = run([exe_bin, *args], capture_output=True, text=True, check=False)
        else:
            proc = run(
                [exe_bin, *args],
                capture_output=True,
                text=True,
                check=False,
                timeout=timeout_s,
            )
    except subprocess.TimeoutExpired as exc:
        timeout_note = f" after {timeout_s:g}s" if timeout_s is not None else ""
        raise RuntimeError(f"{error_context} timed out{timeout_note}.") from exc
    if proc.returncode != 0:
        detail = proc.stderr.strip() or proc.stdout.strip() or f"unknown {tool} error"
        raise RuntimeError(f"{error_context}: {detail}")
    return proc.stdout


def _has_git_scope(repo_root: Path, pathspecs: Sequence[str]) -> bool:
    """Return True when `pathspecs` is non-empty inside an initialized git worktree."""
    # Guard `.git` up front so `git -C` inside isolated `tmp_path` dirs never walks up to the enclosing repo.
    return bool(pathspecs) and (repo_root / ".git").exists()


def _ls_untracked(
    repo_root: Path,
    pathspecs: Sequence[str],
    *,
    which_fn: Callable[[str], str | None] | None,
    run_fn: Callable[..., subprocess.CompletedProcess[str]] | None,
) -> set[str]:
    """Run `git ls-files --others` under `pathspecs` and return repo-relative path strings."""
    stdout = run_git(
        repo_root,
        "ls-files",
        "--others",
        "--exclude-standard",
        "--",
        *pathspecs,
        error_context="git ls-files failed",
        which_fn=which_fn,
        run_fn=run_fn,
    )
    return {ln.strip() for ln in stdout.splitlines() if ln.strip()}


def run_git(
    repo_root: Path,
    *args: str,
    timeout_s: float | None = None,
    error_context: str = "git command failed",
    which_fn: Callable[[str], str | None] | None = None,
    run_fn: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> str:
    """Invoke `git -C <repo_root> <args...>` with fail-fast error handling and return stdout."""
    return run_cli(
        "git",
        ["-C", str(repo_root), *args],
        timeout_s=timeout_s,
        error_context=error_context,
        which_fn=which_fn,
        run_fn=run_fn,
    )


def git_untracked_files(
    repo_root: Path,
    pathspecs: Sequence[str],
    *,
    which_fn: Callable[[str], str | None] | None = None,
    run_fn: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> set[str]:
    """Return non-ignored untracked repo-relative paths under `pathspecs`."""
    if not _has_git_scope(repo_root, pathspecs):
        return set()
    return _ls_untracked(repo_root, pathspecs, which_fn=which_fn, run_fn=run_fn)


def git_changed_files(
    repo_root: Path,
    since_ref: str,
    pathspecs: Sequence[str],
    *,
    which_fn: Callable[[str], str | None] | None = None,
    run_fn: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> set[str]:
    """Return subset of `pathspecs` modified or untracked relative to `since_ref`."""
    if not _has_git_scope(repo_root, pathspecs):
        return set()
    diff_stdout = run_git(
        repo_root,
        "diff",
        "--name-only",
        since_ref,
        "--",
        *pathspecs,
        error_context=f"git diff --name-only failed for '{since_ref}'",
        which_fn=which_fn,
        run_fn=run_fn,
    )
    changed = {ln.strip() for ln in diff_stdout.splitlines() if ln.strip()}
    changed.update(_ls_untracked(repo_root, pathspecs, which_fn=which_fn, run_fn=run_fn))
    return changed
