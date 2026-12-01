"""Unit tests for `scripts/harvest_feedback.py`.

Purpose:
  Verify GitHub REST/GraphQL comment harvesting, pagination, resolved/outdated filtering,
  thread grouping, `--since` / `--after-review-id` filtering, `apex-preview-loc` fallbacks,
  eye reactions, Markdown rendering, and CLI fail-fast error handling.

Usage:
  pytest -v scripts/tests/test_harvest_feedback.py

Invariants:
  - Runs strictly against stubbed `gh` CLI responses and `tmp_path` outputs.
  - All test functions stay `<= 60` LOC with single-invariant assertions.
"""

from __future__ import annotations

import json
from pathlib import Path

import harvest_feedback
import pytest

from tests.conftest import FakeGhRunner, FakeProc, gql_threads_payload, write_text


def test_harvest_feedback_slug_and_missing_gh(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify repository slug validation and fail-fast errors when `gh` is unavailable."""
    for bad_slug in ("invalid_repo_no_slash", "a/", "/b", "a/b/c"):
        with pytest.raises(ValueError):
            harvest_feedback.resolve_repo_slug(bad_slug)
    assert harvest_feedback.resolve_repo_slug("Ethanex8/apex") == "Ethanex8/apex"

    monkeypatch.setattr(harvest_feedback.shutil, "which", lambda _n: None)
    with pytest.raises(RuntimeError):
        harvest_feedback.resolve_repo_slug()
    with pytest.raises(RuntimeError):
        harvest_feedback.fetch_gh_json("repos/a/b/issues/1/comments")
    with pytest.raises(RuntimeError):
        harvest_feedback.fetch_review_thread_states("Ethanex8/apex", 3)


def test_harvest_feedback_pr_normalization_and_cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify comment harvesting, multi-page REST arrays, bot filtering, and CLI exit paths."""
    monkeypatch.setattr(harvest_feedback.shutil, "which", lambda _n: "/bin/gh")
    page1 = json.dumps([{"id": 1, "path": "ch1.md", "line": 19, "body": "Cut off text", "user": {"login": "Ethanex8", "type": "User"}}])
    page2 = json.dumps([{"id": 2, "path": "ch1.md", "line": 20, "body": "   ", "user": {"login": "Ethanex8", "type": "User"}}])
    graphql = gql_threads_payload([
        {"id": "PRRT_1", "isResolved": False, "isOutdated": False, "comments": {"nodes": [{"databaseId": 1}]}},
    ])
    runner = FakeGhRunner(
        {
            "pulls/3/comments": f"{page1}\n{page2}",
            "pulls/3/reviews": json.dumps([{"id": 3, "body": "Overall nice", "user": {"login": "Ethanex8", "type": "User"}}]),
            "issues/3/comments": json.dumps([
                {"id": 4, "body": "bot noise", "user": {"login": "vercel[bot]", "type": "Bot"}},
                {"id": 5, "body": f"{harvest_feedback.PREVIEW_COMMENT_MARKER}\nPreview link", "user": {"login": "Ethanex8", "type": "User"}},
            ]),
            "empty": "",
            "dictpayload": json.dumps({"message": "unexpected object"}),
        },
        graphql_payload=graphql,
    )
    monkeypatch.setattr(harvest_feedback.subprocess, "run", runner)
    out_json = tmp_path / "pr3.json"
    assert harvest_feedback.main(["--pr", "3", "--out", str(out_json)]) == 0
    saved = json.loads(out_json.read_text(encoding="utf-8"))
    assert len(saved["items"]) == 2
    assert saved["items"][0]["body"] == "Cut off text"
    assert saved["items"][0]["thread_id"] == "PRRT_1"
    assert saved["items"][0]["is_resolved"] is False
    assert harvest_feedback.main(["--pr", "3", "--include-bots"]) == 0
    assert "No human feedback" in harvest_feedback.format_feedback_markdown(9, [])
    assert harvest_feedback.fetch_gh_json("repos/Ethanex8/apex/empty") == []
    with pytest.raises(RuntimeError, match="Unexpected non-list JSON"):
        harvest_feedback.fetch_gh_json("repos/Ethanex8/apex/dictpayload")

    monkeypatch.setattr(harvest_feedback.subprocess, "run", FakeGhRunner({}))
    with pytest.raises(RuntimeError):
        harvest_feedback.fetch_gh_json("repos/Ethanex8/apex/bad/endpoint")
    assert harvest_feedback.main(["--pr", "3"]) == 1


def test_harvest_feedback_thread_filtering_and_pagination(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify GraphQL reviewThreads pagination, resolved thread filtering, and GraphQL error paths."""
    monkeypatch.setattr(harvest_feedback.shutil, "which", lambda _n: "/bin/gh")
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

    monkeypatch.setattr(harvest_feedback.subprocess, "run", _run_paged)
    unresolved = harvest_feedback.normalize_pr_feedback("Ethanex8/apex", 7)
    assert len(unresolved) == 1
    assert unresolved[0]["thread_id"] == "T_OPEN"

    all_items = harvest_feedback.normalize_pr_feedback("Ethanex8/apex", 7, include_resolved=True)
    assert len(all_items) == 2
    assert all_items[1]["is_resolved"] is True
    assert "(resolved; outdated)" in harvest_feedback.format_feedback_markdown(7, all_items)

    monkeypatch.setattr(harvest_feedback.subprocess, "run", lambda cmd, **_kw: FakeProc(cmd, 0, "[]", ""))
    with pytest.raises(RuntimeError, match="Unexpected GraphQL payload"):
        harvest_feedback.fetch_review_thread_states("Ethanex8/apex", 7)
    monkeypatch.setattr(harvest_feedback.subprocess, "run", lambda cmd, **_kw: FakeProc(cmd, 0, json.dumps({"errors": [{"message": "bad"}]}), ""))
    with pytest.raises(RuntimeError, match="graphql returned errors"):
        harvest_feedback.fetch_review_thread_states("Ethanex8/apex", 7)


def test_harvest_feedback_thread_grouping_and_since_filters(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify inline thread reply grouping, outdated flags, and --since / --after-review-id filtering."""
    monkeypatch.setattr(harvest_feedback.shutil, "which", lambda _n: "/bin/gh")
    gql = gql_threads_payload([
        {"id": "T_GRP", "isResolved": False, "isOutdated": True, "comments": {"nodes": [{"databaseId": 100}, {"databaseId": 101}]}},
    ])
    inline = json.dumps([
        {"id": 101, "in_reply_to_id": 100, "path": "ch1.md", "line": 12, "created_at": "2026-11-24T02:00:00Z", "body": "Fixed", "user": {"login": "Ethanex8", "type": "User"}},
        {"id": 100, "path": "ch1.md", "line": 12, "created_at": "2026-11-24T01:00:00Z", "body": "Critique", "user": {"login": "reviewer", "type": "User"}},
    ])
    reviews = json.dumps([
        {"id": 50, "submitted_at": "2026-11-24T00:30:00Z", "body": "Old review", "user": {"login": "reviewer", "type": "User"}},
        {"id": 55, "submitted_at": "2026-11-24T02:30:00Z", "body": "New review", "user": {"login": "reviewer", "type": "User"}},
    ])
    monkeypatch.setattr(
        harvest_feedback.subprocess,
        "run",
        FakeGhRunner({"pulls/9/comments": inline, "pulls/9/reviews": reviews, "issues/9/comments": "[]"}, graphql_payload=gql),
    )
    items = harvest_feedback.normalize_pr_feedback("Ethanex8/apex", 9, since="2026-11-24T01:30:00Z", after_review_id=50)
    assert len(items) == 2
    assert items[0]["id"] == 100
    assert items[0]["reply_count"] == 1
    assert items[0]["last_author"] == "Ethanex8"
    assert items[0]["is_outdated"] is True
    assert items[1]["id"] == 55
    md = harvest_feedback.format_feedback_markdown(9, items)
    assert "outdated; 1 reply, last: @Ethanex8" in md
    assert "[thread=T_GRP root=100]" in md
    with pytest.raises(ValueError):
        harvest_feedback.parse_iso_timestamp("   ")


def test_harvest_feedback_preview_loc_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify harvest_feedback populates missing path/line from apex-preview-loc markers."""
    monkeypatch.setattr(harvest_feedback.shutil, "which", lambda _n: "/bin/gh")
    gql = gql_threads_payload([
        {"id": "T_FILE", "isResolved": False, "isOutdated": False, "comments": {"nodes": [{"databaseId": 301}]}},
    ])
    inline = json.dumps([{
        "id": 301,
        "path": "systems/brain/chapters/01_isa_and_binary_arithmetic.md",
        "line": None,
        "body": "Clarify bit range.\n\n<!-- apex-preview-loc: path=systems/brain/chapters/01_isa_and_binary_arithmetic.md line=42-43 -->",
        "user": {"login": "Ethanex8", "type": "User"},
    }])
    issue_comments = json.dumps([
        {"id": 302, "body": "Check figure.\n<!-- apex-preview-loc: path=VISION.md line=15 -->", "user": {"login": "Ethanex8", "type": "User"}},
        {"id": 303, "body": "Already fixed.\n<!-- apex-preview-resolved: 1 -->", "user": {"login": "Ethanex8", "type": "User"}},
        {"id": 304, "body": "Reply to fixed.\n<!-- apex-preview-reply-to: 303 -->", "user": {"login": "Ethanex8", "type": "User"}},
        {"id": 305, "body": "<!-- apex-preview-state: root=302 resolved=1 -->", "user": {"login": "Ethanex8", "type": "User"}},
    ])
    monkeypatch.setattr(
        harvest_feedback.subprocess,
        "run",
        FakeGhRunner({"pulls/11/comments": inline, "pulls/11/reviews": "[]", "issues/11/comments": issue_comments}, graphql_payload=gql),
    )
    items = harvest_feedback.normalize_pr_feedback("Ethanex8/apex", 11)
    assert len(items) == 1
    assert items[0]["line"] == 42
    assert items[0]["body"] == "Clarify bit range."
    all_items = harvest_feedback.normalize_pr_feedback("Ethanex8/apex", 11, include_resolved=True)
    assert len(all_items) == 3
    assert all_items[1]["path"] == "VISION.md"
    assert all_items[1]["is_resolved"] is True
    assert all_items[2]["is_resolved"] is True
    replies = all_items[2]["replies"]
    assert isinstance(replies, list)
    assert replies[0]["body"] == "Reply to fixed."
    assert harvest_feedback._extract_preview_location("plain text") == (None, None)


def test_harvest_feedback_ack_eyes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify ack_feedback_eyes targets human comments/replies, skips agent replies/reviews, and handles CLI."""
    monkeypatch.setattr(harvest_feedback.shutil, "which", lambda _n: "/bin/gh")
    posted: list[list[str]] = []

    def _run_ack_stub(cmd: list[str], **_kw: object) -> FakeProc:
        """Record POST reaction commands or fail on injected error repo."""
        if "reactions" in cmd[-3] or any(arg.endswith("/reactions") for arg in cmd):
            if "fail-repo" in " ".join(cmd):
                return FakeProc(cmd, 1, "", "Forbidden")
            posted.append(cmd)
            return FakeProc(cmd, 0, "{}", "")
        return FakeProc(cmd, 0, "[]", "")

    monkeypatch.setattr(harvest_feedback.subprocess, "run", _run_ack_stub)
    items: list[dict[str, object]] = [
        {"id": 10, "source": "inline", "author": "Ethanex8", "body": "Fix wording", "replies": []},
        {"id": 20, "source": "issue", "author": "Ethanex8", "body": "Root", "replies": [{"id": 21, "body": "🤖 **[Antigravity]** Done"}, {"id": 22, "body": "Human follow-up"}]},
        {"id": 30, "source": "issue", "author": "Ethanex8", "body": "Answered", "replies": [{"id": 31, "body": "<!-- apex-preview-reply-to: 30 -->\n🤖 [Antigravity]: Fixed."}]},
        {"id": 40, "source": "review", "author": "Ethanex8", "body": "Summary note", "replies": []},
        {"id": 45, "source": "review", "author": "Ethanex8", "body": "Review", "replies": [{"id": 46, "source": "issue", "body": "Follow-up"}]},
        {"id": 50, "source": "inline", "author": "Ethanex8", "body": "[Antigravity] Bot root", "replies": []},
        {"id": 60, "source": "issue", "author": "Ethanex8", "body": "Malformed reply", "replies": ["bad"]},
    ]
    assert harvest_feedback.ack_feedback_eyes("Ethanex8/apex", items) == 3
    assert posted[0][4] == "repos/Ethanex8/apex/pulls/comments/10/reactions"
    assert posted[1][4] == "repos/Ethanex8/apex/issues/comments/22/reactions"
    assert posted[2][4] == "repos/Ethanex8/apex/issues/comments/46/reactions"
    with pytest.raises(RuntimeError, match="reaction failed"):
        harvest_feedback.ack_feedback_eyes("Ethanex8/fail-repo", items[:1])

    monkeypatch.setattr(harvest_feedback, "normalize_pr_feedback", lambda *_a, **_kw: items[:1])
    assert harvest_feedback.main(["--repo", "Ethanex8/apex", "--pr", "10", "--ack-eyes"]) == 0
    assert len(posted) == 4
    blocker = write_text(tmp_path / "file_blocker", "not a directory\n")
    assert harvest_feedback.main(["--repo", "Ethanex8/apex", "--pr", "10", "--ack-eyes", "--out", str(blocker / "out.json")]) == 1
    assert len(posted) == 4


def test_harvest_feedback_groups_preview_replies(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify preview-anchored replies attach to parent review/issue items with reply_count metadata."""
    reviews_payload = [
        {
            "id": 900,
            "submitted_at": "2026-11-24T10:00:00Z",
            "body": "Initial review question",
            "user": {"login": "reviewer", "type": "User"},
        }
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
    ]

    def _fake_gh(endpoint: str) -> list[dict[str, object]]:
        """Return mocked review and issue comment payloads for reply grouping tests."""
        if endpoint.endswith("/reviews"):
            return reviews_payload
        if endpoint.endswith("/issues/9/comments"):
            return issues_payload
        return []

    monkeypatch.setattr(harvest_feedback, "fetch_gh_json", _fake_gh)
    monkeypatch.setattr(harvest_feedback, "fetch_review_thread_states", lambda _r, _p: {})
    items = harvest_feedback.normalize_pr_feedback("Ethanex8/apex", 9, since="2026-11-24T10:30:00Z")
    assert len(items) == 2
    assert items[0]["id"] == 900
    assert items[0]["reply_count"] == 1
    assert items[0]["last_author"] == "agent"
    assert items[1]["id"] == 902
