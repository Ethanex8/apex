"""Shared fixtures, filesystem builders, git helpers, and `gh` stubs for `scripts/tests/`.

Purpose:
  Centralize repeated test setup (`write_text`, `init_git_repo`, `FakeProc`,
  `FakeGhRunner`, `gql_threads_payload`, `FakeClock`, and `fake_import_no_playwright`)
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

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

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

    def __init__(
        self, responses: dict[str, str], *, graphql_payload: str | None = None
    ) -> None:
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


class FakeClock:
    """Deterministic monotonic clock and sleep accumulator for watcher interval/timeout tests."""

    def __init__(self, initial_s: float = 0.0) -> None:
        """Initialize fake monotonic timestamp at `initial_s` with zero sleeps recorded."""
        self.now = initial_s
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        """Return current synthetic monotonic timestamp in seconds."""
        return self.now

    def sleep(self, seconds: float) -> None:
        """Advance synthetic monotonic clock by `seconds` and record sleep call."""
        self.sleeps.append(seconds)
        self.now += seconds


def fake_import_no_playwright(name: str, *args: Any, **kwargs: Any) -> Any:
    """Simulate a Python environment lacking the `playwright` package."""
    if name.startswith("playwright"):
        raise ImportError("no playwright")
    return _REAL_IMPORT(name, *args, **kwargs)
