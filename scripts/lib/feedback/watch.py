"""Async-friendly GitHub PR feedback and merge/close watcher loop.

Purpose:
  Poll a GitHub PR at fixed intervals comparing comment/reply keys and submitted
  non-bot review IDs against a baseline snapshot, waking callers cleanly on
  new feedback, merge/close state transitions, or timeout exhaustion.

Usage:
  from lib.feedback.watch import WatchConfig, watch_pr_until_feedback

Invariants:
  - Checks PR closed/merged state before sleeping so closed PRs return immediately.
  - Bounds consecutive transient `gh` errors via `max_consecutive_errors`.
"""

from __future__ import annotations

import math
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from lib.enums import WatchExitCode
from lib.feedback.models import FeedbackItem, FeedbackSnapshot, PrCloseState
from lib.feedback.normalize import normalize_pr_feedback
from lib.feedback.render import format_feedback_markdown
from lib.github_api import fetch_gh_json, fetch_gh_object, is_bot_account

DEFAULT_POLL_INTERVAL_S = 25.0
DEFAULT_MAX_DURATION_S = 3600.0
DEFAULT_MAX_CONSECUTIVE_ERRORS = 5


@dataclass(frozen=True)
class WatchConfig:
    """Runtime polling bounds and injectable collaborators for `watch_pr_until_feedback`."""

    repo: str
    pr_number: int
    interval_s: float = DEFAULT_POLL_INTERVAL_S
    max_polls: int | None = None
    max_duration_s: float | None = DEFAULT_MAX_DURATION_S
    max_consecutive_errors: int = DEFAULT_MAX_CONSECUTIVE_ERRORS
    sleep_fn: Callable[[float], None] | None = None
    monotonic_fn: Callable[[], float] | None = None
    which_fn: Callable[[str], str | None] | None = None
    run_fn: Callable[..., subprocess.CompletedProcess[str]] | None = None


def extract_comment_keys(items: Sequence[FeedbackItem]) -> frozenset[str]:
    """Collect source-namespaced root and reply keys from normalized feedback items."""
    keys: set[str] = set()
    for item in items:
        source = item.source.value
        if item.id is not None:
            keys.add(f"{source}:{item.id}")
        for reply in item.replies:
            if reply.id is not None:
                # Prefix reply IDs with `source` because inline/issue comments use separate ID spaces.
                keys.add(f"{source}:reply:{reply.id}")
    return frozenset(keys)


def extract_human_review_ids(
    repo: str,
    pr_number: int,
    *,
    which_fn: Callable[[str], str | None] | None = None,
    run_fn: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> frozenset[int]:
    """Fetch PR review IDs authored by non-bot accounts (including bodyless approvals)."""
    reviews = fetch_gh_json(
        f"repos/{repo}/pulls/{pr_number}/reviews", which_fn=which_fn, run_fn=run_fn
    )
    ids: set[int] = set()
    for rev in reviews:
        user_raw = rev.get("user")
        user = user_raw if isinstance(user_raw, dict) else {}
        if is_bot_account(user):
            continue
        state = str(rev.get("state") or "").upper()
        # Skip unsent draft reviews; only submitted human review events should wake the watcher.
        if state == "PENDING":
            continue
        if isinstance(raw_id := rev.get("id"), int):
            ids.add(raw_id)
    return frozenset(ids)


def capture_snapshot(
    repo: str,
    pr_number: int,
    *,
    which_fn: Callable[[str], str | None] | None = None,
    run_fn: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> FeedbackSnapshot:
    """Capture current comment/reply keys and submitted human review IDs for `pr_number`."""
    # Include resolved threads in the delta baseline so resolving a thread is not miscounted.
    items = normalize_pr_feedback(
        repo, pr_number, include_resolved=True, which_fn=which_fn, run_fn=run_fn
    )
    return FeedbackSnapshot(
        comment_keys=extract_comment_keys(items),
        review_ids=extract_human_review_ids(repo, pr_number, which_fn=which_fn, run_fn=run_fn),
    )


def find_new_activity(
    baseline: FeedbackSnapshot, current: FeedbackSnapshot
) -> tuple[list[str], list[int]]:
    """Return sorted `(new_comment_keys, new_review_ids)` added since `baseline`."""
    return (
        sorted(current.comment_keys - baseline.comment_keys),
        sorted(current.review_ids - baseline.review_ids),
    )


def fetch_pr_close_state(
    repo: str,
    pr_number: int,
    *,
    which_fn: Callable[[str], str | None] | None = None,
    run_fn: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> PrCloseState:
    """Return `PrCloseState(closed, merged)` for `pr_number` from single-PR GitHub metadata."""
    data = fetch_gh_object(f"repos/{repo}/pulls/{pr_number}", which_fn=which_fn, run_fn=run_fn)
    return PrCloseState(
        closed=str(data.get("state") or "").lower() == "closed",
        merged=bool(data.get("merged") or data.get("merged_at")),
    )


def validate_watch_params(
    pr_number: int,
    interval_s: float,
    max_polls: int | None,
    max_duration_s: float | None,
    max_consecutive_errors: int,
) -> None:
    """Validate watcher loop bounds upfront so invalid parameters fail before API calls."""
    if pr_number <= 0:
        raise ValueError(f"--pr must be positive (got {pr_number}).")
    if not math.isfinite(interval_s) or interval_s <= 0:
        raise ValueError(f"--interval must be finite and positive (got {interval_s}).")
    if max_polls is not None and max_polls <= 0:
        raise ValueError(f"--max-polls must be positive when set (got {max_polls}).")
    if max_duration_s is not None and (not math.isfinite(max_duration_s) or max_duration_s <= 0):
        raise ValueError(
            f"--max-duration must be finite and positive when set (got {max_duration_s})."
        )
    if max_consecutive_errors <= 0:
        raise ValueError(f"max_consecutive_errors must be positive (got {max_consecutive_errors}).")


def _emit_detected_activity(
    cfg: WatchConfig, new_comments: list[str], new_reviews: list[int]
) -> None:
    """Print newly detected feedback count and unresolved items in Markdown."""
    unresolved = normalize_pr_feedback(
        cfg.repo, cfg.pr_number, which_fn=cfg.which_fn, run_fn=cfg.run_fn
    )
    print(
        f"Detected new activity on PR #{cfg.pr_number}: "
        f"{len(new_comments)} comment(s), {len(new_reviews)} review(s)."
    )
    print(format_feedback_markdown(cfg.pr_number, unresolved))


def _emit_close_state(pr_number: int, close_state: PrCloseState) -> None:
    """Print merged or closed PR lifecycle summary for wakeup consumers."""
    outcome = "merged" if close_state.merged else "closed"
    print(f"PR #{pr_number} {outcome} — review cycle complete.")


def _emit_idle_pause(pr_number: int, elapsed_s: float) -> None:
    """Print clean pause notice when the idle watch window expires."""
    minutes = max(1, round(elapsed_s / 60.0)) if elapsed_s >= 60.0 else 0
    window = f"{minutes} minute(s)" if minutes else f"{elapsed_s:g}s"
    print(f"No new activity on PR #{pr_number} after {window}; pausing watcher.")


def _sleep_before_poll(
    deadline: float | None,
    interval_s: float,
    monotonic_fn: Callable[[], float],
    sleep_fn: Callable[[float], None],
) -> bool:
    """Sleep up to `interval_s` respecting `deadline`, returning False once expired."""
    if deadline is None:
        sleep_fn(interval_s)
        return True
    remaining_s = deadline - monotonic_fn()
    if remaining_s <= 0:
        return False
    sleep_fn(min(interval_s, remaining_s))
    return True


def watch_pr_until_feedback(
    repo: str,
    pr_number: int,
    *,
    interval_s: float = DEFAULT_POLL_INTERVAL_S,
    max_polls: int | None = None,
    max_duration_s: float | None = DEFAULT_MAX_DURATION_S,
    max_consecutive_errors: int = DEFAULT_MAX_CONSECUTIVE_ERRORS,
    config: WatchConfig | None = None,
) -> int:
    """Poll `repo` PR `#pr_number`; return `0` on feedback or merge/close, or `2` on timeout."""
    cfg = config or WatchConfig(
        repo=repo,
        pr_number=pr_number,
        interval_s=interval_s,
        max_polls=max_polls,
        max_duration_s=max_duration_s,
        max_consecutive_errors=max_consecutive_errors,
    )
    validate_watch_params(
        cfg.pr_number,
        cfg.interval_s,
        cfg.max_polls,
        cfg.max_duration_s,
        cfg.max_consecutive_errors,
    )
    close_state = fetch_pr_close_state(
        cfg.repo, cfg.pr_number, which_fn=cfg.which_fn, run_fn=cfg.run_fn
    )
    if close_state.closed:
        _emit_close_state(cfg.pr_number, close_state)
        return WatchExitCode.OK

    monotonic = cfg.monotonic_fn or time.monotonic
    sleep = cfg.sleep_fn or time.sleep
    baseline = capture_snapshot(
        cfg.repo, cfg.pr_number, which_fn=cfg.which_fn, run_fn=cfg.run_fn
    )
    start_t = monotonic()
    deadline = start_t + cfg.max_duration_s if cfg.max_duration_s is not None else None
    polls = 0
    consecutive_errors = 0
    last_error: RuntimeError | None = None
    while cfg.max_polls is None or polls < cfg.max_polls:
        if not _sleep_before_poll(deadline, cfg.interval_s, monotonic, sleep):
            if last_error is not None:
                raise last_error
            _emit_idle_pause(cfg.pr_number, monotonic() - start_t)
            return WatchExitCode.TIMEOUT
        polls += 1
        try:
            current = capture_snapshot(
                cfg.repo, cfg.pr_number, which_fn=cfg.which_fn, run_fn=cfg.run_fn
            )
            new_comments, new_reviews = find_new_activity(baseline, current)
            if new_comments or new_reviews:
                _emit_detected_activity(cfg, new_comments, new_reviews)
                return WatchExitCode.OK
            close_state = fetch_pr_close_state(
                cfg.repo, cfg.pr_number, which_fn=cfg.which_fn, run_fn=cfg.run_fn
            )
            consecutive_errors = 0
            last_error = None
        except RuntimeError as exc:
            consecutive_errors += 1
            last_error = exc
            print(
                f"WARN: transient poll error ({consecutive_errors}/{cfg.max_consecutive_errors}): {exc}",
                file=sys.stderr,
            )
            if consecutive_errors >= cfg.max_consecutive_errors:
                raise
            continue
        if close_state.closed:
            _emit_close_state(cfg.pr_number, close_state)
            return WatchExitCode.OK
    if last_error is not None:
        raise last_error
    return WatchExitCode.TIMEOUT
