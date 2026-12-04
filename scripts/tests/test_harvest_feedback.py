"""Unit tests for `scripts/harvest_feedback.py` and `scripts/lib/feedback/`.

Purpose:
  Verify GitHub REST/GraphQL comment harvesting, pagination, resolved/outdated filtering,
  thread grouping, `--since` / `--after-review-id` filtering, `apex-preview-loc` fallbacks,
  eye reactions, Markdown rendering, and CLI fail-fast error handling.

Usage:
  uv run --with-requirements requirements-dev.txt pytest -v scripts/tests/test_harvest_feedback.py

Invariants:
  - Runs strictly against stubbed `gh` CLI responses and `tmp_path` outputs.
  - Uses zero cross-module `_private` accesses.
"""

from __future__ import annotations

import json
import subprocess
from collections.abc import Callable
from datetime import UTC
from pathlib import Path

import harvest_feedback
import pytest
from lib.enums import FeedbackSource
from lib.feedback import (
    PREVIEW_COMMENT_MARKER,
    FeedbackItem,
    FeedbackReply,
    ack_feedback_eyes,
    extract_preview_location,
    format_feedback_markdown,
    normalize_pr_feedback,
    parse_iso_timestamp,
)
from lib.feedback.normalize import fetch_review_thread_states
from lib.github_api import fetch_gh_json, resolve_repo_slug

from tests.conftest import FakeGhRunner, FakeProc, gql_threads_payload, write_text


def test_harvest_feedback_slug_and_missing_gh() -> None:
    """Verify repository slug validation and fail-fast errors when `gh` is unavailable."""
    for bad_slug in ("invalid_repo_no_slash", "a/", "/b", "a/b/c"):
        with pytest.raises(ValueError):
            resolve_repo_slug(bad_slug)
    assert resolve_repo_slug("Ethanex8/apex") == "Ethanex8/apex"

    def _missing_gh(_name: str) -> None:
        """Simulate absent `gh` executable on PATH."""
        return None

    with pytest.raises(RuntimeError):
        resolve_repo_slug(which_fn=_missing_gh)
    with pytest.raises(RuntimeError):
        fetch_gh_json("repos/a/b/issues/1/comments", which_fn=_missing_gh)
    with pytest.raises(RuntimeError):
        fetch_review_thread_states("Ethanex8/apex", 3, which_fn=_missing_gh)


def _sample_pr3_runner() -> FakeGhRunner:
    """Build a stub `FakeGhRunner` serving multi-page comments, reviews, and threads for PR #3."""
    page1 = json.dumps([
        {"id": 1, "path": "ch1.md", "line": 19, "body": "Cut off text", "user": {"login": "Ethanex8", "type": "User"}}
    ])
    page2 = json.dumps([
        {"id": 2, "path": "ch1.md", "line": 20, "body": "   ", "user": {"login": "Ethanex8", "type": "User"}}
    ])
    graphql = gql_threads_payload([
        {"id": "PRRT_1", "isResolved": False, "isOutdated": False, "comments": {"nodes": [{"databaseId": 1}]}},
    ])
    return FakeGhRunner(
        {
            "pulls/3/comments": f"{page1}\n{page2}",
            "pulls/3/reviews": json.dumps([
                {"id": 3, "body": "Overall nice", "user": {"login": "Ethanex8", "type": "User"}}
            ]),
            "issues/3/comments": json.dumps([
                {"id": 4, "body": "bot noise", "user": {"login": "vercel[bot]", "type": "Bot"}},
                {"id": 5, "body": f"{PREVIEW_COMMENT_MARKER}\nPreview link", "user": {"login": "Ethanex8", "type": "User"}},
            ]),
            "empty": "",
            "dictpayload": json.dumps({"message": "unexpected object"}),
        },
        graphql_payload=graphql,
    )


def test_harvest_feedback_pr_normalization_and_cli(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify comment harvesting, multi-page REST arrays, bot filtering, and CLI exit paths."""
    runner = _sample_pr3_runner()
    monkeypatch.setattr(
        harvest_feedback,
        "normalize_pr_feedback",
        lambda r, p, **kw: normalize_pr_feedback(r, p, **kw, which_fn=lambda _n: "/bin/gh", run_fn=runner),
    )
    monkeypatch.setattr(
        harvest_feedback,
        "resolve_repo_slug",
        lambda repo=None: resolve_repo_slug(repo, which_fn=lambda _n: "/bin/gh", run_fn=runner),
    )

    out_json = tmp_path / "pr3.json"
    assert harvest_feedback.main(["--pr", "3", "--out", str(out_json)]) == 0
    saved = json.loads(out_json.read_text(encoding="utf-8"))
    assert len(saved["items"]) == 2
    assert saved["items"][0]["body"] == "Cut off text"
    assert saved["items"][0]["thread_id"] == "PRRT_1"
    assert saved["items"][0]["is_resolved"] is False
    assert harvest_feedback.main(["--pr", "3", "--include-bots"]) == 0
    assert "No human feedback" in format_feedback_markdown(9, [])


def test_harvest_feedback_fetch_errors_and_cli_exit(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify `fetch_gh_json` edge cases and non-zero CLI exit when API calls fail."""
    runner = _sample_pr3_runner()
    assert fetch_gh_json("repos/Ethanex8/apex/empty", which_fn=lambda _n: "/bin/gh", run_fn=runner) == []
    with pytest.raises(RuntimeError, match="Unexpected non-list JSON"):
        fetch_gh_json("repos/Ethanex8/apex/dictpayload", which_fn=lambda _n: "/bin/gh", run_fn=runner)

    fail_runner = FakeGhRunner({})
    with pytest.raises(RuntimeError):
        fetch_gh_json("repos/Ethanex8/apex/bad/endpoint", which_fn=lambda _n: "/bin/gh", run_fn=fail_runner)
    monkeypatch.setattr(
        harvest_feedback,
        "resolve_repo_slug",
        lambda repo=None: resolve_repo_slug(repo, which_fn=lambda _n: "/bin/gh", run_fn=runner),
    )
    monkeypatch.setattr(
        harvest_feedback,
        "normalize_pr_feedback",
        lambda r, p, **kw: normalize_pr_feedback(r, p, **kw, which_fn=lambda _n: "/bin/gh", run_fn=fail_runner),
    )
    assert harvest_feedback.main(["--pr", "3"]) == 1


def test_harvest_feedback_thread_filtering_and_pagination() -> None:
    """Verify GraphQL reviewThreads pagination, resolved filtering, and malformed payload guards."""
    page1 = gql_threads_payload(
        [{"id": "T_OPEN", "isResolved": False, "isOutdated": False, "comments": {"nodes": [{"databaseId": 10}]}}],
        has_next=True,
        end_cursor="CUR1",
    )
    page2 = gql_threads_payload(
        [{"id": "T_DONE", "isResolved": True, "isOutdated": True, "comments": {"nodes": [{"databaseId": 20}]}}],
    )
    rest_comments = json.dumps([
        {"id": 10, "path": "ch1.md", "line": 5, "body": "Open comment", "user": {"login": "Ethanex8", "type": "User"}},
        {"id": 20, "path": "ch1.md", "line": 9, "body": "Old resolved", "user": {"login": "Ethanex8", "type": "User"}},
    ])

    def _run_paged(cmd: list[str], **_kw: object) -> FakeProc:
        """Stub multi-page GraphQL reviewThreads and REST PR comment endpoints."""
        if "graphql" in cmd:
            return FakeProc(cmd, 0, page2 if "after=CUR1" in cmd else page1, "")
        return FakeProc(cmd, 0, rest_comments if cmd[-1].endswith("pulls/7/comments") else "[]", "")

    unresolved = normalize_pr_feedback("Ethanex8/apex", 7, which_fn=lambda _n: "/bin/gh", run_fn=_run_paged)
    assert len(unresolved) == 1
    assert unresolved[0].thread_id == "T_OPEN"

    all_items = normalize_pr_feedback(
        "Ethanex8/apex", 7, include_resolved=True, which_fn=lambda _n: "/bin/gh", run_fn=_run_paged
    )
    assert len(all_items) == 2
    assert all_items[1].is_resolved is True
    assert "(resolved; outdated)" in format_feedback_markdown(7, all_items)

    with pytest.raises(RuntimeError, match="Unexpected GraphQL payload"):
        fetch_review_thread_states(
            "Ethanex8/apex", 7, which_fn=lambda _n: "/bin/gh", run_fn=lambda cmd, **_kw: FakeProc(cmd, 0, "[]")
        )
    with pytest.raises(RuntimeError, match="graphql returned errors"):
        fetch_review_thread_states(
            "Ethanex8/apex",
            7,
            which_fn=lambda _n: "/bin/gh",
            run_fn=lambda cmd, **_kw: FakeProc(cmd, 0, json.dumps({"errors": [{"message": "bad"}]}), ""),
        )
    bad_cursor = gql_threads_payload([{"id": ""}], has_next=True, end_cursor="")
    with pytest.raises(RuntimeError, match="empty endCursor"):
        fetch_review_thread_states(
            "Ethanex8/apex",
            7,
            which_fn=lambda _n: "/bin/gh",
            run_fn=lambda cmd, **_kw: FakeProc(cmd, 0, bad_cursor, ""),
        )


def test_harvest_feedback_thread_grouping_and_since_filters() -> None:
    """Verify inline thread reply grouping, outdated flags, and --since / --after-review-id filters."""
    gql = gql_threads_payload([
        {
            "id": "T_GRP",
            "isResolved": False,
            "isOutdated": True,
            "comments": {"nodes": [{"databaseId": 100}, {"databaseId": 101}]},
        },
    ])
    inline = json.dumps([
        {
            "id": 101,
            "in_reply_to_id": 100,
            "path": "ch1.md",
            "line": 12,
            "created_at": "2026-11-24T02:00:00Z",
            "body": "Fixed",
            "user": {"login": "Ethanex8", "type": "User"},
        },
        {
            "id": 100,
            "path": "ch1.md",
            "line": 12,
            "created_at": "2026-11-24T01:00:00Z",
            "body": "Critique",
            "user": {"login": "reviewer", "type": "User"},
        },
    ])
    reviews = json.dumps([
        {"id": 50, "submitted_at": "2026-11-24T00:30:00Z", "body": "Old review", "user": {"login": "reviewer", "type": "User"}},
        {"id": 55, "submitted_at": "2026-11-24T02:30:00Z", "body": "New review", "user": {"login": "reviewer", "type": "User"}},
    ])
    runner = FakeGhRunner(
        {"pulls/9/comments": inline, "pulls/9/reviews": reviews, "issues/9/comments": "[]"},
        graphql_payload=gql,
    )
    items = normalize_pr_feedback(
        "Ethanex8/apex",
        9,
        since="2026-11-24T01:30:00Z",
        after_review_id=50,
        which_fn=lambda _n: "/bin/gh",
        run_fn=runner,
    )
    assert len(items) == 2
    assert items[0].id == 100
    assert len(items[0].replies) == 1
    assert items[0].last_author == "Ethanex8"
    assert items[0].is_outdated is True
    assert items[1].id == 55
    md = format_feedback_markdown(9, items)
    assert "outdated; 1 reply, last: @Ethanex8" in md
    assert "[thread=T_GRP root=100]" in md

    assert parse_iso_timestamp("2026-11-24T01:30:00").tzinfo == UTC
    with pytest.raises(ValueError):
        parse_iso_timestamp("   ")


def test_harvest_feedback_preview_loc_fallback() -> None:
    """Verify harvest_feedback populates missing path/line from apex-preview-loc markers."""
    gql = gql_threads_payload([
        {"id": "T_FILE", "isResolved": False, "isOutdated": False, "comments": {"nodes": [{"databaseId": 301}]}},
    ])
    inline = json.dumps([
        {
            "id": 301,
            "path": "systems/brain/chapters/01_isa_and_binary_arithmetic.md",
            "line": None,
            "body": "Clarify bit range.\n\n<!-- apex-preview-loc: path=systems/brain/chapters/01_isa_and_binary_arithmetic.md line=42-43 -->",
            "user": {"login": "Ethanex8", "type": "User"},
        }
    ])
    issue_comments = json.dumps([
        {
            "id": 302,
            "body": "Check figure.\n<!-- apex-preview-loc: path=VISION.md line=15 -->",
            "user": {"login": "Ethanex8", "type": "User"},
        },
        {
            "id": 303,
            "body": "Already fixed.\n<!-- apex-preview-resolved: 1 -->",
            "user": {"login": "Ethanex8", "type": "User"},
        },
        {
            "id": 304,
            "body": "Reply to fixed.\n<!-- apex-preview-reply-to: 303 -->",
            "user": {"login": "Ethanex8", "type": "User"},
        },
        {
            "id": 305,
            "body": "<!-- apex-preview-state: root=302 resolved=1 -->",
            "user": {"login": "Ethanex8", "type": "User"},
        },
    ])
    runner = FakeGhRunner(
        {"pulls/11/comments": inline, "pulls/11/reviews": "[]", "issues/11/comments": issue_comments},
        graphql_payload=gql,
    )
    items = normalize_pr_feedback("Ethanex8/apex", 11, which_fn=lambda _n: "/bin/gh", run_fn=runner)
    assert len(items) == 1
    assert items[0].line == 42
    assert items[0].body == "Clarify bit range."
    all_items = normalize_pr_feedback(
        "Ethanex8/apex", 11, include_resolved=True, which_fn=lambda _n: "/bin/gh", run_fn=runner
    )
    assert len(all_items) == 3
    assert all_items[1].path == "VISION.md"
    assert all_items[1].is_resolved is True
    assert all_items[2].is_resolved is True
    assert all_items[2].replies[0].body == "Reply to fixed."
    assert extract_preview_location("plain text") == (None, None)


def _ack_stub_and_log() -> tuple[list[list[str]], Callable[..., subprocess.CompletedProcess[str]]]:
    """Return `(posted_cmds, run_stub)` for `ack_feedback_eyes` tests."""
    posted: list[list[str]] = []

    def _run_ack_stub(cmd: list[str], **_kw: object) -> FakeProc:
        """Record POST reaction commands or fail on injected error repo."""
        if any(arg.endswith("/reactions") for arg in cmd):
            if "fail-repo" in " ".join(cmd):
                return FakeProc(cmd, 1, "", "Forbidden")
            posted.append(cmd)
            return FakeProc(cmd, 0, "{}", "")
        return FakeProc(cmd, 0, "[]", "")

    return posted, _run_ack_stub


def test_harvest_feedback_ack_eyes_targets_and_errors() -> None:
    """Verify `ack_feedback_eyes` targets human messages, skips bots/answered, and propagates errors."""
    posted, run_ack_stub = _ack_stub_and_log()
    items = [
        FeedbackItem(10, FeedbackSource.INLINE, "Ethanex8", "ch1.md", None, None, None, "", "Fix wording", "", "Ethanex8"),
        FeedbackItem(
            20, FeedbackSource.ISSUE, "Ethanex8", None, None, None, None, "", "Root", "", "Ethanex8",
            replies=[
                FeedbackReply(21, FeedbackSource.ISSUE, "agent", "", "🤖 **[Antigravity]** Done"),
                FeedbackReply(22, FeedbackSource.ISSUE, "Ethanex8", "", "Human follow-up"),
            ],
        ),
        FeedbackItem(
            30, FeedbackSource.ISSUE, "Ethanex8", None, None, None, None, "", "Answered", "", "Ethanex8",
            replies=[FeedbackReply(31, FeedbackSource.ISSUE, "agent", "", "<!-- apex-preview-reply-to: 30 -->\n🤖 [Antigravity]: Fixed.")],
        ),
        FeedbackItem(40, FeedbackSource.REVIEW, "Ethanex8", None, None, None, None, "", "Summary note", "", "Ethanex8"),
        FeedbackItem(
            45, FeedbackSource.REVIEW, "Ethanex8", None, None, None, None, "", "Review", "", "Ethanex8",
            replies=[FeedbackReply(46, FeedbackSource.ISSUE, "Ethanex8", "", "Follow-up")],
        ),
        FeedbackItem(50, FeedbackSource.INLINE, "Ethanex8", "a.md", 1, None, None, "", "[Antigravity] Bot root", "", "Ethanex8"),
        FeedbackItem(None, FeedbackSource.ISSUE, "Ethanex8", None, None, None, None, "", "Missing ID", "", "Ethanex8"),
    ]
    assert ack_feedback_eyes("Ethanex8/apex", items, which_fn=lambda _n: "/bin/gh", run_fn=run_ack_stub) == 3
    assert posted[0][4] == "repos/Ethanex8/apex/pulls/comments/10/reactions"
    assert posted[1][4] == "repos/Ethanex8/apex/issues/comments/22/reactions"
    assert posted[2][4] == "repos/Ethanex8/apex/issues/comments/46/reactions"
    with pytest.raises(RuntimeError, match="reaction failed"):
        ack_feedback_eyes(
            "Ethanex8/fail-repo", items[:1], which_fn=lambda _n: "/bin/gh", run_fn=run_ack_stub
        )


def test_harvest_feedback_ack_eyes_cli(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify `--ack-eyes` CLI invocation and write-error short-circuiting."""
    posted, run_ack_stub = _ack_stub_and_log()
    sample = [FeedbackItem(10, FeedbackSource.INLINE, "Ethanex8", "ch1.md", None, None, None, "", "Fix", "", "Ethanex8")]
    monkeypatch.setattr(harvest_feedback, "normalize_pr_feedback", lambda *_a, **_kw: sample)
    monkeypatch.setattr(
        harvest_feedback,
        "ack_feedback_eyes",
        lambda repo, batch: ack_feedback_eyes(repo, batch, which_fn=lambda _n: "/bin/gh", run_fn=run_ack_stub),
    )
    assert harvest_feedback.main(["--repo", "Ethanex8/apex", "--pr", "10", "--ack-eyes"]) == 0
    assert len(posted) == 1
    blocker = write_text(tmp_path / "file_blocker", "not a directory\n")
    assert (
        harvest_feedback.main(
            ["--repo", "Ethanex8/apex", "--pr", "10", "--ack-eyes", "--out", str(blocker / "out.json")]
        )
        == 1
    )
    assert len(posted) == 1


def test_harvest_feedback_groups_preview_replies_and_orphan_filter() -> None:
    """Verify preview replies attach to parents and unparented/skipped replies obey filters."""
    reviews_payload = [
        {
            "id": 900,
            "submitted_at": "2026-11-24T10:00:00Z",
            "body": "Initial review question",
            "user": {"login": "reviewer", "type": "User"},
        },
        {
            "id": 890,
            "submitted_at": "2026-11-24T09:00:00Z",
            "body": "Skipped old review",
            "user": {"login": "reviewer", "type": "User"},
        },
    ]
    issues_payload = [
        {
            "id": 901,
            "created_at": "2026-11-24T11:00:00Z",
            "body": "Agent response\n\n<!-- apex-preview-reply-to: 900 -->",
            "user": {"login": "agent", "type": "User"},
        },
        {
            "id": 902,
            "created_at": "2026-11-24T11:05:00Z",
            "body": "Orphan reply\n\n<!-- apex-preview-reply-to: 9999 -->",
            "user": {"login": "agent", "type": "User"},
        },
        {
            "id": 903,
            "created_at": "2026-11-24T11:10:00Z",
            "body": "Reply to skipped review\n\n<!-- apex-preview-reply-to: 890 -->",
            "user": {"login": "agent", "type": "User"},
        },
    ]
    inline_payload = [
        {
            "id": 910,
            "in_reply_to_id": 905,
            "path": "ch1.md",
            "line": 2,
            "created_at": "2026-11-24T08:00:00Z",
            "body": "Old inline",
            "user": {"login": "reviewer", "type": "User"},
        }
    ]
    runner = FakeGhRunner(
        {
            "pulls/9/comments": json.dumps(inline_payload),
            "pulls/9/reviews": json.dumps(reviews_payload),
            "issues/9/comments": json.dumps(issues_payload),
        },
        graphql_payload=gql_threads_payload([]),
    )
    items = normalize_pr_feedback(
        "Ethanex8/apex",
        9,
        since="2026-11-24T10:30:00Z",
        after_review_id=890,
        which_fn=lambda _n: "/bin/gh",
        run_fn=runner,
    )
    assert len(items) == 2
    assert items[0].id == 900
    assert items[0].to_dict()["reply_count"] == 1
    assert items[0].last_author == "agent"
    assert items[1].id == 902
