"""Unit tests for PR diff hunk line-range metadata export and PR feedback watcher tooling.

Purpose:
  Verify unified diff hunk interval parsing, real-git metadata CLI serialization,
  and `watch_pr_feedback.py` poll, timeout, merge/close exit, and gh decoding paths.

Usage:
  uv run --with-requirements requirements-dev.txt pytest -v scripts/tests/test_pr_review_meta.py

Invariants:
  - Runs exclusively against `tmp_path` git repos and monkeypatched `gh` stubs.
  - All test functions stay `<= 60` LOC with single-invariant assertions.
"""

from __future__ import annotations

import json
from pathlib import Path

import export_pr_review_meta
import pytest
import watch_pr_feedback

from tests.conftest import FakeProc, init_git_repo, patch_watch_pr_baseline, run_git


def test_parse_unified_diff_ranges_handles_hunks_and_deletions() -> None:
    """Verify unified diff parser extracts merged commentable/added intervals and skips deleted files."""
    sample_diff = "\n".join([
        "diff --git a/systems/brain/chapters/01.md b/systems/brain/chapters/01.md",
        "index 1111111..2222222 100644",
        "--- a/systems/brain/chapters/01.md",
        "+++ b/systems/brain/chapters/01.md",
        "@@ -10,3 +10,4 @@",
        " context A",
        "-old line",
        "+new line A",
        "+new line B",
        " context B",
        "@@ -40 +41,2 @@",
        "+tail one",
        "+tail two",
        "\\ No newline at end of file",
        "diff --git a/old.md b/old.md",
        "deleted file mode 100644",
        "--- a/old.md",
        "+++ /dev/null",
        "@@ -1,2 +0,0 @@",
        "-gone 1",
        "-gone 2",
        'diff --git "a/dir/with space.md" "b/dir/with space.md"',
        '--- "a/dir/with space.md"',
        '+++ "b/dir/with space.md"',
        "@@ -1 +1 @@",
        "-x",
        "+y",
    ])
    parsed = export_pr_review_meta.parse_unified_diff_ranges(sample_diff)
    assert parsed["systems/brain/chapters/01.md"]["commentable"] == [[10, 13], [41, 42]]
    assert parsed["systems/brain/chapters/01.md"]["added"] == [[11, 12], [41, 42]]
    assert "old.md" not in parsed
    assert parsed["dir/with space.md"]["added"] == [[1, 1]]
    assert export_pr_review_meta._merge_intervals([]) == []
    assert export_pr_review_meta._extract_new_path("") is None


def test_export_pr_review_meta_real_git_repo_and_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Verify git diff integration on a temp repo, CLI file output, stdout output, and validation errors."""
    repo = tmp_path / "repo"
    target = repo / "chapter.md"
    target.parent.mkdir(parents=True)
    target.write_text("line1\nline2\nline3\nline4\nline5\n", encoding="utf-8")
    base_sha = init_git_repo(repo, commit_message="base") or ""

    target.write_text("line1\nline2-edited\nline3\nline4\nline5\nline6-added\n", encoding="utf-8")
    run_git(repo, "add", "chapter.md")
    run_git(repo, "commit", "-m", "head")
    head_sha = run_git(repo, "rev-parse", "HEAD")

    out_file = tmp_path / "out" / "meta.json"
    common = ["--pr", "42", "--repo", "Ethanex8/apex", "--base-sha", base_sha, "--head-sha", head_sha, "--repo-root", str(repo)]
    assert export_pr_review_meta.main([*common, "--out", str(out_file)]) == 0
    payload = json.loads(out_file.read_text(encoding="utf-8"))
    assert payload["enabled"] is True
    assert payload["prNumber"] == 42
    assert payload["prUrl"] == "https://github.com/Ethanex8/apex/pull/42"
    assert payload["files"]["chapter.md"]["added"] == [[2, 2], [6, 6]]

    assert export_pr_review_meta.main(common) == 0
    assert '"prNumber": 42' in capsys.readouterr().out

    for bad_args in (
        ["--pr", "0", "--repo", "Ethanex8/apex", "--base-sha", base_sha, "--head-sha", head_sha, "--repo-root", str(repo)],
        ["--pr", "1", "--repo", "badslug", "--base-sha", base_sha, "--head-sha", head_sha, "--repo-root", str(repo)],
        ["--pr", "1", "--repo", "Ethanex8/apex", "--base-sha", "bad!", "--head-sha", head_sha, "--repo-root", str(repo)],
        ["--pr", "1", "--repo", "Ethanex8/apex", "--base-sha", base_sha, "--head-sha", "bad!", "--repo-root", str(repo)],
        ["--pr", "1", "--repo", "Ethanex8/apex", "--base-sha", "deadbeef", "--head-sha", head_sha, "--repo-root", str(repo)],
    ):
        assert export_pr_review_meta.main(bad_args) == 1


def test_watch_pr_feedback_detection_and_timeout(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify watch_pr_feedback detects new comments/replies/reviews, respects max-polls, and handles timeouts."""
    poll_state = {"step": 0}

    def _fake_normalize(_repo: str, _pr: int, *, include_resolved: bool = False) -> list[dict[str, object]]:
        """Simulate baseline inline comment followed by a new user reply."""
        replies = [{"id": 11, "author": "agent", "body": "Done"}]
        if poll_state["step"] >= 2:
            replies.append({"id": 12, "author": "Ethanex8", "body": "Thanks"})
        return [{"id": 10, "source": "inline", "author": "Ethanex8", "path": "a.md", "line": 5, "body": "Initial", "replies": replies}]

    def _fake_gh_json(_endpoint: str) -> list[dict[str, object]]:
        """Simulate bot/pending reviews followed by an approved human review."""
        poll_state["step"] += 1
        if poll_state["step"] < 3:
            return [{"id": 1, "state": "COMMENTED", "user": {"type": "Bot"}}, {"id": 2, "state": "PENDING", "user": {"type": "User"}}]
        return [{"id": 1, "state": "COMMENTED", "user": {"type": "Bot"}}, {"id": 3, "state": "APPROVED", "user": {"type": "User"}}]

    patch_watch_pr_baseline(monkeypatch)
    monkeypatch.setattr(watch_pr_feedback.harvest_feedback, "normalize_pr_feedback", _fake_normalize)
    monkeypatch.setattr(watch_pr_feedback.harvest_feedback, "fetch_gh_json", _fake_gh_json)

    assert watch_pr_feedback.main(["--pr", "9", "--repo", "Ethanex8/apex", "--interval", "0.01", "--max-polls", "3"]) == 0
    assert "Detected new activity on PR #9: 1 comment(s), 1 review(s)." in capsys.readouterr().out

    poll_state["step"] = 0
    monkeypatch.setattr(watch_pr_feedback.harvest_feedback, "fetch_gh_json", lambda _e: [])
    assert watch_pr_feedback.main(["--pr", "9", "--interval", "0.01", "--max-polls", "1"]) == 2


def test_watch_pr_feedback_max_duration_pause(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify --max-duration pauses cleanly with EXIT_TIMEOUT and supports max_duration_s=None."""
    clock = {"now": 100.0}

    def _advancing_sleep(sec: float) -> None:
        """Advance fake monotonic clock during sleep."""
        clock["now"] += sec

    patch_watch_pr_baseline(monkeypatch)
    monkeypatch.setattr(watch_pr_feedback.time, "monotonic", lambda: clock["now"])
    monkeypatch.setattr(watch_pr_feedback.time, "sleep", _advancing_sleep)

    assert watch_pr_feedback.main(["--pr", "9", "--interval", "30", "--max-duration", "60"]) == 2
    assert "No new activity on PR #9 after 1 minute(s); pausing watcher." in capsys.readouterr().out

    clock["now"] = 0.0
    assert watch_pr_feedback.main(["--pr", "9", "--interval", "5", "--max-duration", "5"]) == 2
    assert "after 5s; pausing watcher." in capsys.readouterr().out
    assert watch_pr_feedback.watch_pr_until_feedback("Ethanex8/apex", 9, interval_s=0.01, max_polls=1, max_duration_s=None) == 2


def test_watch_pr_feedback_cli_bounds_and_reply_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify CLI syntax/parameter bounds, cross-endpoint reply key isolation, and slug resolution failures."""
    def _raise_no_gh(_repo: str | None) -> str:
        """Simulate missing gh CLI or unconfigured remote slug."""
        raise RuntimeError("no gh")

    assert watch_pr_feedback.main(["--help"]) == 0
    for bad_cli in (
        [],
        ["--pr", "abc"],
        ["--pr", "0"],
        ["--pr", "9", "--interval", "nan"],
        ["--pr", "9", "--max-polls", "0"],
        ["--pr", "9", "--max-duration", "0"],
        ["--pr", "9", "--max-duration", "nan"],
    ):
        assert watch_pr_feedback.main(bad_cli) == 1
    keys = watch_pr_feedback._extract_comment_keys(
        [{"id": 1, "source": "inline", "replies": [{"id": 55}]}, {"id": 2, "source": "issue", "replies": [{"id": 55}]}]
    )
    assert "inline:reply:55" in keys
    assert "issue:reply:55" in keys
    assert len(keys) == 4

    monkeypatch.setattr(watch_pr_feedback.harvest_feedback, "resolve_repo_slug", _raise_no_gh)
    assert watch_pr_feedback.main(["--pr", "9"]) == 1


def test_watch_pr_feedback_transient_errors(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify transient gh poll errors retry cleanly while persistent failures raise."""
    calls = {"count": 0}

    def _flaky_reviews(_endpoint: str) -> list[dict[str, object]]:
        """Fail once transiently, recover cleanly, then fail repeatedly to trigger abort."""
        calls["count"] += 1
        if calls["count"] == 2:
            raise RuntimeError("unexpected end of JSON input")
        if calls["count"] >= 4:
            raise RuntimeError("persistent network failure")
        return []

    patch_watch_pr_baseline(monkeypatch)
    monkeypatch.setattr(watch_pr_feedback.harvest_feedback, "fetch_gh_json", _flaky_reviews)
    assert watch_pr_feedback.watch_pr_until_feedback("Ethanex8/apex", 9, interval_s=0.01, max_polls=2) == 2
    assert "WARN: transient poll error (1/5)" in capsys.readouterr().err

    with pytest.raises(RuntimeError, match="persistent network failure"):
        watch_pr_feedback.watch_pr_until_feedback("Ethanex8/apex", 9, interval_s=0.01, max_polls=3, max_consecutive_errors=2)

    calls["count"] = 0

    def _raise_after_baseline(_r: str, _p: int) -> watch_pr_feedback.FeedbackSnapshot:
        """Return empty baseline on call 1, then raise on bounded polls."""
        calls["count"] += 1
        if calls["count"] == 1:
            return watch_pr_feedback.FeedbackSnapshot(frozenset(), frozenset())
        raise RuntimeError("bounded poll error")

    monkeypatch.setattr(watch_pr_feedback, "capture_snapshot", _raise_after_baseline)
    with pytest.raises(RuntimeError, match="bounded poll error"):
        watch_pr_feedback.watch_pr_until_feedback("Ethanex8/apex", 9, interval_s=0.01, max_polls=1, max_consecutive_errors=5)
    calls["count"] = 0
    clock = {"now": 0.0}

    def _advancing_sleep(sec: float) -> None:
        """Advance fake monotonic clock by `sec` seconds."""
        clock["now"] += sec

    monkeypatch.setattr(watch_pr_feedback.time, "monotonic", lambda: clock["now"])
    monkeypatch.setattr(watch_pr_feedback.time, "sleep", _advancing_sleep)
    with pytest.raises(RuntimeError, match="bounded poll error"):
        watch_pr_feedback.watch_pr_until_feedback("Ethanex8/apex", 9, interval_s=5.0, max_duration_s=5.0, max_consecutive_errors=5)
    with pytest.raises(ValueError, match="max_consecutive_errors"):
        watch_pr_feedback.watch_pr_until_feedback("Ethanex8/apex", 9, max_consecutive_errors=0)


def test_watch_pr_feedback_exits_on_merge_or_close(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify watch_pr_feedback exits immediately on already-closed PRs and mid-poll merge transitions."""
    sleep_calls = {"n": 0}

    def _count_sleep(_sec: float) -> None:
        """Increment synthetic sleep call counter."""
        sleep_calls["n"] += 1

    patch_watch_pr_baseline(monkeypatch)
    monkeypatch.setattr(watch_pr_feedback.time, "sleep", _count_sleep)

    monkeypatch.setattr(watch_pr_feedback, "fetch_gh_object", lambda _e: {"state": "closed", "merged": False})
    assert watch_pr_feedback.watch_pr_until_feedback("Ethanex8/apex", 10, interval_s=0.01, max_polls=3) == 0
    assert sleep_calls["n"] == 0
    assert "PR #10 closed" in capsys.readouterr().out

    state_seq = iter([{"state": "open", "merged": False}, {"state": "closed", "merged_at": "2026-11-25T03:00:00Z"}])
    monkeypatch.setattr(watch_pr_feedback, "fetch_gh_object", lambda _e: next(state_seq))
    assert watch_pr_feedback.watch_pr_until_feedback("Ethanex8/apex", 10, interval_s=0.01, max_polls=3) == 0
    assert sleep_calls["n"] == 1
    assert "PR #10 merged" in capsys.readouterr().out


def test_fetch_gh_object_decoding_and_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify fetch_gh_object validates gh CLI availability, exit code, and JSON object payload."""
    def _raise_timeout(*_a: object, **_k: object) -> FakeProc:
        """Simulate a timed-out gh subprocess call."""
        raise watch_pr_feedback.subprocess.TimeoutExpired(["gh"], 30.0)

    monkeypatch.setattr(watch_pr_feedback.shutil, "which", lambda _name: None)
    with pytest.raises(RuntimeError, match="Missing required 'gh'"):
        watch_pr_feedback.fetch_gh_object("repos/a/b/pulls/1")

    monkeypatch.setattr(watch_pr_feedback.shutil, "which", lambda _name: "/usr/bin/gh")
    monkeypatch.setattr(watch_pr_feedback.subprocess, "run", lambda *_a, **_k: FakeProc(["gh"], 1, "", "boom"))
    with pytest.raises(RuntimeError, match="boom"):
        watch_pr_feedback.fetch_gh_object("repos/a/b/pulls/1")

    monkeypatch.setattr(watch_pr_feedback.subprocess, "run", lambda *_a, **_k: FakeProc(["gh"], 0, "[]"))
    with pytest.raises(RuntimeError, match="non-object"):
        watch_pr_feedback.fetch_gh_object("repos/a/b/pulls/1")

    monkeypatch.setattr(watch_pr_feedback.subprocess, "run", lambda *_a, **_k: FakeProc(["gh"], 0, "{bad"))
    with pytest.raises(RuntimeError, match="Invalid JSON"):
        watch_pr_feedback.fetch_gh_object("repos/a/b/pulls/1")

    monkeypatch.setattr(watch_pr_feedback.subprocess, "run", _raise_timeout)
    with pytest.raises(RuntimeError, match="timed out"):
        watch_pr_feedback.fetch_gh_object("repos/a/b/pulls/1")

    monkeypatch.setattr(watch_pr_feedback.subprocess, "run", lambda *_a, **_k: FakeProc(["gh"], 0, '{"state":"open"}'))
    assert watch_pr_feedback.fetch_gh_object("repos/a/b/pulls/1") == {"state": "open"}
