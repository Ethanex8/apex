"""Shared fixtures, filesystem builders, git helpers, and `gh` stubs for `scripts/tests/`.

Purpose:
  Centralize repeated test setup (`write_text`, `init_git_repo`, `FakeGhRunner`,
  `gql_threads_payload`, `patch_watch_pr_baseline`, and `fake_import_no_playwright`)
  and keep `scripts/` on `sys.path` without per-file path boilerplate.

Usage:
  Automatically loaded by pytest; import helpers directly via `from tests.conftest import ...`.

Invariants:
  - Every test executed against these helpers operates exclusively inside `tmp_path` or mocks.
  - All functions and classes carry docstrings and stay modular (`<= 80` LOC).
"""

from __future__ import annotations

import builtins
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import watch_pr_feedback  # noqa: E402 — loaded after ensuring scripts/ precedes tests on sys.path

_REAL_IMPORT = builtins.__import__


def write_text(path: Path, text: str) -> Path:
    """Create parent directories, write UTF-8 `text` to `path`, and return `path`."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def run_git(repo: Path, *args: str) -> str:
    """Execute `git -C <repo> <args...>` cleanly and return stripped stdout."""
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def init_git_repo(repo: Path, *, commit_message: str | None = None) -> str | None:
    """Initialize a git worktree at `repo`, configure identity, and optionally commit all files."""
    run_git(repo, "init")
    run_git(repo, "config", "user.name", "Apex Test")
    run_git(repo, "config", "user.email", "apex-test@example.com")
    if commit_message is None:
        return None
    run_git(repo, "add", ".")
    run_git(repo, "commit", "-m", commit_message)
    return run_git(repo, "rev-parse", "HEAD")


class FakeProc(subprocess.CompletedProcess[str]):
    """Lightweight `subprocess.CompletedProcess[str]` builder with positional defaults for tests."""

    def __init__(
        self,
        cmd: list[str] | tuple[str, ...] = ("stub",),
        returncode: int = 0,
        stdout: str = "",
        stderr: str = "",
    ) -> None:
        """Initialize synthetic subprocess result with `returncode`, `stdout`, and `stderr`."""
        super().__init__(list(cmd), returncode, stdout, stderr)


class FakeGhRunner:
    """Callable `subprocess.run` stub serving canned `gh` CLI JSON payloads by endpoint suffix."""

    def __init__(self, responses: dict[str, str], *, graphql_payload: str | None = None) -> None:
        """Store canned endpoint suffix -> stdout JSON payload mapping and optional GraphQL payload."""
        self.responses = responses
        self.graphql_payload = graphql_payload

    def __call__(self, cmd: list[str], **_kw: object) -> subprocess.CompletedProcess[str]:
        """Return synthetic `gh repo view`, `gh api graphql`, or REST `CompletedProcess` response."""
        if "repo" in cmd and "view" in cmd:
            return FakeProc(cmd, 0, "Ethanex8/apex\n", "")
        if "graphql" in cmd and self.graphql_payload is not None:
            return FakeProc(cmd, 0, self.graphql_payload, "")
        ep = cmd[-1]
        for key, payload in self.responses.items():
            if ep.endswith(key):
                return FakeProc(cmd, 0, payload, "")
        return FakeProc(cmd, 1, "", "API 404")


def gql_threads_payload(
    nodes: list[dict[str, object]],
    *,
    has_next: bool = False,
    end_cursor: str | None = None,
) -> str:
    """Build a synthetic GitHub GraphQL `reviewThreads` response JSON string."""
    return json.dumps({
        "data": {
            "repository": {
                "pullRequest": {
                    "reviewThreads": {
                        "pageInfo": {"hasNextPage": has_next, "endCursor": end_cursor},
                        "nodes": nodes,
                    }
                }
            }
        }
    })


def patch_watch_pr_baseline(
    monkeypatch: pytest.MonkeyPatch,
    *,
    state: str = "open",
    merged: bool = False,
    merged_at: str | None = None,
) -> None:
    """Stub baseline `watch_pr_feedback` dependencies (sleep, repo slug, REST endpoints, PR object)."""
    monkeypatch.setattr(watch_pr_feedback.time, "sleep", lambda _sec: None)
    monkeypatch.setattr(watch_pr_feedback.harvest_feedback, "normalize_pr_feedback", lambda _r, _p, **_k: [])
    monkeypatch.setattr(watch_pr_feedback.harvest_feedback, "fetch_gh_json", lambda _e: [])
    monkeypatch.setattr(watch_pr_feedback.harvest_feedback, "resolve_repo_slug", lambda r: r or "Ethanex8/apex")
    pr_obj: dict[str, object] = {"state": state, "merged": merged}
    if merged_at is not None:
        pr_obj["merged_at"] = merged_at
    monkeypatch.setattr(watch_pr_feedback, "fetch_gh_object", lambda _e: pr_obj)


def fake_import_no_playwright(name: str, *args: Any, **kwargs: Any) -> Any:
    """Simulate a Python environment lacking the `playwright` package."""
    if name.startswith("playwright"):
        raise ImportError("no playwright")
    return _REAL_IMPORT(name, *args, **kwargs)
