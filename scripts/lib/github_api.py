"""Unified GitHub CLI (`gh`) wrapper, JSON decoders, and reaction helpers.

Purpose:
  Consolidate `gh api` REST pagination, single-object queries, `gh repo view` slug
  detection, and idempotent reaction posting shared across PR feedback tools.

Usage:
  from lib.github_api import DEFAULT_GH_TIMEOUT_S, fetch_gh_json, fetch_gh_object, resolve_repo_slug

Invariants:
  - Always fails fast with explicit `RuntimeError` when `gh` is missing, times out, or returns invalid JSON.
  - Supports injectable `which_fn` / `run_fn` callbacks defaulting cleanly to `shutil.which` / `subprocess.run`.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from collections.abc import Callable, Sequence

from lib.vcs import require_executable, run_cli, validate_repo_slug

DEFAULT_GH_TIMEOUT_S = 30.0
UNKNOWN_AUTHOR = "unknown"


def run_gh_command(
    args: Sequence[str],
    *,
    timeout_s: float | None = None,
    error_context: str = "gh command failed",
    which_fn: Callable[[str], str | None] | None = None,
    run_fn: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> str:
    """Invoke `gh <args...>` with fail-fast error handling and return stdout."""
    return run_cli(
        "gh",
        args,
        timeout_s=timeout_s,
        error_context=error_context,
        which_fn=which_fn,
        run_fn=run_fn,
    )


def require_gh_bin(which_fn: Callable[[str], str | None] | None = None) -> str:
    """Return resolved `gh` binary path on PATH or raise `RuntimeError`."""
    return require_executable(
        "gh", error_message="Missing required 'gh' CLI on PATH", which_fn=which_fn
    )


def resolve_repo_slug(
    explicit_repo: str | None = None,
    *,
    which_fn: Callable[[str], str | None] | None = None,
    run_fn: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> str:
    """Return `owner/repo` from `--repo` or active `gh repo view`, failing fast if unavailable."""
    if explicit_repo:
        return validate_repo_slug(explicit_repo)
    out = run_gh_command(
        ["repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner"],
        timeout_s=DEFAULT_GH_TIMEOUT_S,
        error_context="Failed to detect GitHub repository",
        which_fn=which_fn,
        run_fn=run_fn,
    ).strip()
    if not out:
        raise RuntimeError("Failed to detect GitHub repository: unknown error")
    return out


def fetch_gh_json(
    endpoint: str,
    *,
    which_fn: Callable[[str], str | None] | None = None,
    run_fn: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> list[dict[str, object]]:
    """Invoke `gh api --paginate` for `endpoint` and decode single or multi-page JSON arrays."""
    raw = run_gh_command(
        ["api", "--paginate", endpoint],
        timeout_s=DEFAULT_GH_TIMEOUT_S,
        error_context=f"gh api '{endpoint}' failed",
        which_fn=which_fn,
        run_fn=run_fn,
    ).strip()
    if not raw:
        return []

    # `gh api --paginate` concatenates one JSON array per page (`[...][...]`) across >30-item endpoints.
    decoder = json.JSONDecoder()
    items: list[dict[str, object]] = []
    idx = 0
    while idx < len(raw):
        while idx < len(raw) and raw[idx].isspace():
            idx += 1
        try:
            chunk, next_idx = decoder.raw_decode(raw, idx)
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"Invalid JSON payload from '{endpoint}': {exc}") from exc
        if not isinstance(chunk, list):
            raise RuntimeError(
                f"Unexpected non-list JSON payload from '{endpoint}': {type(chunk).__name__}"
            )
        items.extend(chunk)
        idx = next_idx
    return items


def fetch_gh_object(
    endpoint: str,
    *,
    which_fn: Callable[[str], str | None] | None = None,
    run_fn: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> dict[str, object]:
    """Invoke `gh api <endpoint>` for a single-resource JSON object, failing fast on errors."""
    stdout = run_gh_command(
        ["api", endpoint],
        timeout_s=DEFAULT_GH_TIMEOUT_S,
        error_context=f"gh api '{endpoint}' failed",
        which_fn=which_fn or shutil.which,
        run_fn=run_fn or subprocess.run,
    )
    try:
        payload = json.loads(stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Invalid JSON payload from '{endpoint}': {exc}") from exc
    if not isinstance(payload, dict):
        raise RuntimeError(
            f"Unexpected non-object JSON payload from '{endpoint}': {type(payload).__name__}"
        )
    return payload


def extract_user_map(entry: dict[str, object]) -> dict[str, object]:
    """Return normalized `user` mapping from a GitHub comment or review payload."""
    user_raw = entry.get("user")
    return user_raw if isinstance(user_raw, dict) else {}


def author_login(user: dict[str, object]) -> str:
    """Extract author login from `user`, falling back to `UNKNOWN_AUTHOR`."""
    return str(user.get("login") or UNKNOWN_AUTHOR)


def is_bot_account(user: dict[str, object]) -> bool:
    """Return True when a GitHub user object represents a Bot account."""
    return str(user.get("type") or "").lower() == "bot"
