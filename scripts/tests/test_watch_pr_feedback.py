"""Unit tests for PR feedback watcher tooling (`scripts/watch_pr_feedback.py` & `lib/feedback/watch.py`).

Purpose:
  Verify comment/reply/review key extraction, poll timeouts, `--max-duration` idle pauses,
  transient vs. persistent `gh` error handling, and merge/close exit behavior.

Usage:
  uv run --with-requirements requirements-dev.txt pytest -v scripts/tests/test_watch_pr_feedback.py

Invariants:
  - Executes against injectable `FakeClock` and synthetic `gh` subprocess stubs.
  - Zero cross-module `_private` accesses.
"""

from __future__ import annotations

import json
import subprocess

import pytest
import watch_pr_feedback
from lib.enums import FeedbackSource, WatchExitCode
from lib.feedback import FeedbackItem, FeedbackReply, FeedbackSnapshot
from lib.feedback.normalize import fetch_review_thread_states
from lib.feedback.watch import WatchConfig, extract_comment_keys, watch_pr_until_feedback

from tests.conftest import FakeClock, FakeProc, gql_threads_payload


def _watch_runner(
    *,
    comments_fn=None,
    reviews_fn=None,
    pr_state_fn=None,
):
    """Build a synthetic `subprocess.run` dispatcher for `watch_pr_until_feedback`."""
    def _run(cmd: list[str], **_kw: object) -> FakeProc:
        """Dispatch GraphQL, REST comments, reviews, and PR state requests cleanly."""
        if "graphql" in cmd:
            return FakeProc(cmd, 0, gql_threads_payload([]), "")
        ep = cmd[-1]
        if "/pulls/" in ep and ep.endswith("/comments"):
            payload = comments_fn() if comments_fn else []
            return FakeProc(cmd, 0, json.dumps(payload), "")
        if ep.endswith("/reviews"):
            payload = reviews_fn() if reviews_fn else []
            return FakeProc(cmd, 0, json.dumps(payload), "")
        if ep.endswith("/pulls/9") or ep.endswith("/pulls/10"):
            payload = pr_state_fn() if pr_state_fn else {"state": "open", "merged": False}
            return FakeProc(cmd, 0, json.dumps(payload), "")
        return FakeProc(cmd, 0, "[]", "")

    return _run


def test_watch_pr_feedback_detection_cli(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify `watch_pr_feedback` detects new replies and submitted reviews over polls."""
    step_state = {"poll": 0}

    def _comments() -> list[dict[str, object]]:
        """Return initial thread plus a new human reply once poll >= 2."""
        entries: list[dict[str, object]] = [
            {
                "id": 10,
                "path": "a.md",
                "line": 5,
                "body": "Initial",
                "created_at": "2026-11-24T01:00:00Z",
                "user": {"login": "Ethanex8", "type": "User"},
            },
            {
                "id": 11,
                "in_reply_to_id": 10,
                "path": "a.md",
                "line": 5,
                "body": "Done",
                "created_at": "2026-11-24T01:01:00Z",
                "user": {"login": "agent", "type": "User"},
            },
        ]
        if step_state["poll"] >= 2:
            entries.append({
                "id": 12,
                "in_reply_to_id": 10,
                "path": "a.md",
                "line": 5,
                "body": "Thanks",
                "created_at": "2026-11-24T01:02:00Z",
                "user": {"login": "Ethanex8", "type": "User"},
            })
        return entries

    def _reviews() -> list[dict[str, object]]:
        """Emit bot + pending reviews initially, then an approved human review on step 3."""
        step_state["poll"] += 1
        if step_state["poll"] < 3:
            return [
                {"id": 1, "state": "COMMENTED", "user": {"type": "Bot"}},
                {"id": 2, "state": "PENDING", "user": {"type": "User"}},
            ]
        return [
            {"id": 1, "state": "COMMENTED", "user": {"type": "Bot"}},
            {"id": 3, "state": "APPROVED", "user": {"type": "User"}},
        ]

    clock = FakeClock()
    runner = _watch_runner(comments_fn=_comments, reviews_fn=_reviews)
    monkeypatch.setattr(watch_pr_feedback, "resolve_repo_slug", lambda r: r or "Ethanex8/apex")
    monkeypatch.setattr(
        watch_pr_feedback,
        "watch_pr_until_feedback",
        lambda repo, pr, **kw: watch_pr_until_feedback(
            repo,
            pr,
            config=WatchConfig(
                repo=repo,
                pr_number=pr,
                interval_s=kw["interval_s"],
                max_polls=kw["max_polls"],
                max_duration_s=kw["max_duration_s"],
                sleep_fn=clock.sleep,
                monotonic_fn=clock.monotonic,
                which_fn=lambda _n: "/bin/gh",
                run_fn=runner,
            ),
        ),
    )
    assert watch_pr_feedback.main(["--pr", "9", "--repo", "Ethanex8/apex", "--interval", "0.01", "--max-polls", "3"]) == WatchExitCode.OK
    assert "Detected new activity on PR #9: 1 comment(s), 1 review(s)." in capsys.readouterr().out


def test_watch_pr_feedback_poll_timeout() -> None:
    """Verify `watch_pr_until_feedback` returns TIMEOUT when `--max-polls` expires idle."""
    clock = FakeClock()
    idle_cfg = WatchConfig(
        repo="Ethanex8/apex",
        pr_number=9,
        interval_s=0.01,
        max_polls=1,
        sleep_fn=clock.sleep,
        monotonic_fn=clock.monotonic,
        which_fn=lambda _n: "/bin/gh",
        run_fn=_watch_runner(),
    )
    assert watch_pr_until_feedback("Ethanex8/apex", 9, config=idle_cfg) == WatchExitCode.TIMEOUT


def test_watch_pr_feedback_max_duration_pause(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify --max-duration pauses cleanly with TIMEOUT (2) and supports unbounded max_duration_s=None."""
    clock = FakeClock(initial_s=100.0)
    monkeypatch.setattr(watch_pr_feedback, "resolve_repo_slug", lambda r: r or "Ethanex8/apex")
    monkeypatch.setattr(
        watch_pr_feedback,
        "watch_pr_until_feedback",
        lambda repo, pr, **kw: watch_pr_until_feedback(
            repo,
            pr,
            config=WatchConfig(
                repo=repo,
                pr_number=pr,
                interval_s=kw["interval_s"],
                max_polls=kw["max_polls"],
                max_duration_s=kw["max_duration_s"],
                sleep_fn=clock.sleep,
                monotonic_fn=clock.monotonic,
                which_fn=lambda _n: "/bin/gh",
                run_fn=_watch_runner(),
            ),
        ),
    )

    assert watch_pr_feedback.main(["--pr", "9", "--interval", "30", "--max-duration", "60"]) == WatchExitCode.TIMEOUT
    assert "No new activity on PR #9 after 1 minute(s); pausing watcher." in capsys.readouterr().out

    clock.now = 0.0
    assert watch_pr_feedback.main(["--pr", "9", "--interval", "5", "--max-duration", "5"]) == WatchExitCode.TIMEOUT
    assert "after 5s; pausing watcher." in capsys.readouterr().out

    no_deadline_cfg = WatchConfig(
        repo="Ethanex8/apex",
        pr_number=9,
        interval_s=0.01,
        max_polls=1,
        max_duration_s=None,
        sleep_fn=clock.sleep,
        monotonic_fn=clock.monotonic,
        which_fn=lambda _n: "/bin/gh",
        run_fn=_watch_runner(),
    )
    assert watch_pr_until_feedback("Ethanex8/apex", 9, config=no_deadline_cfg) == WatchExitCode.TIMEOUT


def test_watch_pr_feedback_cli_bounds_and_reply_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify CLI syntax/parameter bounds, cross-endpoint reply key isolation, and slug failures."""
    assert watch_pr_feedback.main(["--help"]) == WatchExitCode.OK
    for bad_cli in (
        [],
        ["--pr", "abc"],
        ["--pr", "0"],
        ["--pr", "9", "--interval", "nan"],
        ["--pr", "9", "--max-polls", "0"],
        ["--pr", "9", "--max-duration", "0"],
        ["--pr", "9", "--max-duration", "nan"],
    ):
        assert watch_pr_feedback.main(bad_cli) == WatchExitCode.ERROR

    items = [
        FeedbackItem(
            1,
            FeedbackSource.INLINE,
            "u",
            "a.md",
            1,
            None,
            None,
            "",
            "root",
            "",
            "u",
            replies=[FeedbackReply(55, FeedbackSource.INLINE, "u", "", "reply")],
        ),
        FeedbackItem(
            2,
            FeedbackSource.ISSUE,
            "u",
            None,
            None,
            None,
            None,
            "",
            "issue",
            "",
            "u",
            replies=[FeedbackReply(55, FeedbackSource.ISSUE, "u", "", "reply")],
        ),
    ]
    keys = extract_comment_keys(items)
    assert "inline:reply:55" in keys
    assert "issue:reply:55" in keys
    assert len(keys) == 4

    def _raise_no_gh(_repo: str | None = None) -> str:
        """Simulate missing gh CLI."""
        raise RuntimeError("no gh")

    monkeypatch.setattr(watch_pr_feedback, "resolve_repo_slug", _raise_no_gh)
    assert watch_pr_feedback.main(["--pr", "9"]) == WatchExitCode.ERROR


def test_watch_pr_feedback_transient_retry_and_persistent_fail(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify transient `gh` poll errors retry cleanly while persistent failures raise."""
    clock = FakeClock()

    def _make_flaky_run(*, fail_once_at: int | None = None, fail_from: int | None = None):
        """Return a `subprocess.run` stub that fails `/reviews` on configured call counts."""
        calls = {"count": 0}

        def _run(cmd: list[str], **_kw: object) -> FakeProc:
            """Simulate transient or persistent `/reviews` failures during polling."""
            if cmd[-1].endswith("/reviews"):
                calls["count"] += 1
                if fail_once_at is not None and calls["count"] == fail_once_at:
                    return FakeProc(cmd, 1, "", "unexpected end of JSON input")
                if fail_from is not None and calls["count"] >= fail_from:
                    return FakeProc(cmd, 1, "", "persistent network failure")
                return FakeProc(cmd, 0, "[]", "")
            if "graphql" in cmd:
                return FakeProc(cmd, 0, gql_threads_payload([]), "")
            if cmd[-1].endswith("/pulls/9"):
                return FakeProc(cmd, 0, '{"state":"open","merged":false}', "")
            return FakeProc(cmd, 0, "[]", "")

        return _run

    # Baseline calls `/reviews` twice (calls 1..2); fail transiently on poll 1 (call 3).
    cfg_ok = WatchConfig(
        repo="Ethanex8/apex",
        pr_number=9,
        interval_s=0.01,
        max_polls=2,
        sleep_fn=clock.sleep,
        monotonic_fn=clock.monotonic,
        which_fn=lambda _n: "/bin/gh",
        run_fn=_make_flaky_run(fail_once_at=3),
    )
    assert watch_pr_until_feedback("Ethanex8/apex", 9, config=cfg_ok) == WatchExitCode.TIMEOUT
    assert "WARN: transient poll error (1/5)" in capsys.readouterr().err

    cfg_fail = WatchConfig(
        repo="Ethanex8/apex",
        pr_number=9,
        interval_s=0.01,
        max_polls=3,
        max_consecutive_errors=2,
        sleep_fn=clock.sleep,
        monotonic_fn=clock.monotonic,
        which_fn=lambda _n: "/bin/gh",
        run_fn=_make_flaky_run(fail_from=3),
    )
    with pytest.raises(RuntimeError, match="persistent network failure"):
        watch_pr_until_feedback("Ethanex8/apex", 9, config=cfg_fail)


def test_watch_pr_feedback_poll_timeout_errors_and_validation() -> None:
    """Verify poll subprocess timeouts propagate on exhaustion and invalid thresholds fail."""
    clock = FakeClock()
    calls = {"count": 0}

    def _timeout_run(cmd: list[str], **_kw: object) -> FakeProc:
        """Succeed during baseline setup, then raise TimeoutExpired inside polling."""
        if cmd[-1].endswith("/pulls/9"):
            return FakeProc(cmd, 0, '{"state":"open","merged":false}', "")
        if "graphql" in cmd:
            calls["count"] += 1
            if calls["count"] >= 2:
                raise subprocess.TimeoutExpired(["gh"], 30.0)
            return FakeProc(cmd, 0, gql_threads_payload([]), "")
        return FakeProc(cmd, 0, "[]", "")

    bounded_cfg = WatchConfig(
        repo="Ethanex8/apex",
        pr_number=9,
        interval_s=5.0,
        max_duration_s=5.0,
        max_consecutive_errors=5,
        sleep_fn=clock.sleep,
        monotonic_fn=clock.monotonic,
        which_fn=lambda _n: "/bin/gh",
        run_fn=_timeout_run,
    )
    with pytest.raises(RuntimeError, match="timed out"):
        watch_pr_until_feedback("Ethanex8/apex", 9, config=bounded_cfg)

    calls["count"] = 0
    max_polls_cfg = WatchConfig(
        repo="Ethanex8/apex",
        pr_number=9,
        interval_s=0.01,
        max_polls=1,
        max_consecutive_errors=5,
        sleep_fn=clock.sleep,
        monotonic_fn=clock.monotonic,
        which_fn=lambda _n: "/bin/gh",
        run_fn=_timeout_run,
    )
    with pytest.raises(RuntimeError, match="timed out"):
        watch_pr_until_feedback("Ethanex8/apex", 9, config=max_polls_cfg)

    with pytest.raises(ValueError, match="max_consecutive_errors"):
        watch_pr_until_feedback("Ethanex8/apex", 9, max_consecutive_errors=0)

    base = FeedbackSnapshot(frozenset({"inline:1"}), frozenset({10}))
    assert base.comment_keys == frozenset({"inline:1"})


def test_watch_pr_feedback_exits_on_merge_or_close(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify watch_pr_feedback exits immediately on already-closed PRs and mid-poll merge transitions."""
    clock = FakeClock()
    closed_cfg = WatchConfig(
        repo="Ethanex8/apex",
        pr_number=10,
        interval_s=0.01,
        max_polls=3,
        sleep_fn=clock.sleep,
        monotonic_fn=clock.monotonic,
        which_fn=lambda _n: "/bin/gh",
        run_fn=_watch_runner(pr_state_fn=lambda: {"state": "closed", "merged": False}),
    )
    assert watch_pr_until_feedback("Ethanex8/apex", 10, config=closed_cfg) == WatchExitCode.OK
    assert len(clock.sleeps) == 0
    assert "PR #10 closed" in capsys.readouterr().out

    states = iter([
        {"state": "open", "merged": False},
        {"state": "closed", "merged_at": "2026-11-25T03:00:00Z"},
    ])
    merged_cfg = WatchConfig(
        repo="Ethanex8/apex",
        pr_number=10,
        interval_s=0.01,
        max_polls=3,
        sleep_fn=clock.sleep,
        monotonic_fn=clock.monotonic,
        which_fn=lambda _n: "/bin/gh",
        run_fn=_watch_runner(pr_state_fn=lambda: next(states)),
    )
    assert watch_pr_until_feedback("Ethanex8/apex", 10, config=merged_cfg) == WatchExitCode.OK
    assert len(clock.sleeps) == 1
    assert "PR #10 merged" in capsys.readouterr().out


def test_fetch_review_thread_states_invalid_json_and_gql_retry(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify `fetch_review_thread_states` wraps invalid JSON and watcher retries truncated GraphQL JSON."""
    with pytest.raises(RuntimeError, match="Invalid GraphQL JSON"):
        fetch_review_thread_states(
            "Ethanex8/apex",
            9,
            which_fn=lambda _n: "/bin/gh",
            run_fn=lambda cmd, **_kw: FakeProc(cmd, 0, "{bad", ""),
        )

    clock = FakeClock()
    gql_calls = {"count": 0}

    def _flaky_gql_run(cmd: list[str], **_kw: object) -> FakeProc:
        """Return valid baseline GraphQL, truncated JSON on first poll, then clean JSON."""
        if "graphql" in cmd:
            gql_calls["count"] += 1
            if gql_calls["count"] == 2:
                return FakeProc(cmd, 0, "{bad", "")
            return FakeProc(cmd, 0, gql_threads_payload([]), "")
        if cmd[-1].endswith("/pulls/9"):
            return FakeProc(cmd, 0, '{"state":"open","merged":false}', "")
        return FakeProc(cmd, 0, "[]", "")

    cfg = WatchConfig(
        repo="Ethanex8/apex",
        pr_number=9,
        interval_s=0.01,
        max_polls=2,
        sleep_fn=clock.sleep,
        monotonic_fn=clock.monotonic,
        which_fn=lambda _n: "/bin/gh",
        run_fn=_flaky_gql_run,
    )
    assert watch_pr_until_feedback("Ethanex8/apex", 9, config=cfg) == WatchExitCode.TIMEOUT
    assert gql_calls["count"] == 3
    assert "WARN: transient poll error (1/5)" in capsys.readouterr().err
