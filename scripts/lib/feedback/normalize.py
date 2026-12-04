"""Fetch, group, filter, and acknowledge GitHub PR review feedback threads.

Purpose:
  Normalize paginated GitHub REST comments/reviews together with GraphQL inline
  thread resolution states and preview reply anchors into typed `FeedbackItem` lists,
  and post idempotent `eyes` reactions onto newly picked-up human messages.

Usage:
  from lib.feedback.normalize import ack_feedback_eyes, normalize_pr_feedback

Invariants:
  - Never treats GraphQL resolution errors silently; fails fast on malformed payloads.
  - Skips agent-authored replies and review summaries when computing `eyes` reaction targets.
"""

from __future__ import annotations

import json
import subprocess
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from typing import NamedTuple

from lib.enums import FeedbackSource
from lib.feedback.models import (
    PREVIEW_REPLY_RE,
    PREVIEW_RESOLVED_RE,
    PREVIEW_STATE_RE,
    FeedbackItem,
    FeedbackReply,
    ReviewThreadState,
    build_base_item,
    entry_timestamp,
    is_agent_authored_comment,
    parse_iso_timestamp,
    passes_since,
    visible_entry_body_and_user,
)
from lib.github_api import (
    DEFAULT_GH_TIMEOUT_S,
    author_login,
    extract_user_map,
    fetch_gh_json,
    require_gh_bin,
    run_gh_command,
)

REVIEW_THREADS_QUERY = """
query($owner: String!, $name: String!, $pr: Int!, $after: String) {
  repository(owner: $owner, name: $name) {
    pullRequest(number: $pr) {
      reviewThreads(first: 100, after: $after) {
        pageInfo {
          hasNextPage
          endCursor
        }
        nodes {
          id
          isResolved
          isOutdated
          comments(first: 100) {
            nodes {
              databaseId
            }
          }
        }
      }
    }
  }
}
""".strip()


class _ThreadSortKey(NamedTuple):
    """Chronological sort key placing root inline comments ahead of replies."""

    is_reply: int
    created_at: datetime
    comment_id: int


def _thread_sort_key(
    pair: tuple[dict[str, object], ReviewThreadState | None],
) -> _ThreadSortKey:
    """Sort root comments ahead of replies and order replies chronologically in UTC."""
    entry = pair[0]
    is_reply = 0 if entry.get("in_reply_to_id") is None else 1
    ts_str = entry_timestamp(entry)
    dt = parse_iso_timestamp(ts_str) if ts_str else datetime.max.replace(tzinfo=UTC)
    raw_id = entry.get("id")
    cid = raw_id if isinstance(raw_id, int) else 0
    return _ThreadSortKey(is_reply=is_reply, created_at=dt, comment_id=cid)


def _record_thread_nodes(
    conn: dict[str, object], comment_map: dict[int, ReviewThreadState]
) -> None:
    """Populate `comment_map` from one GraphQL `reviewThreads` connection page."""
    nodes = conn.get("nodes")
    if not isinstance(nodes, list):
        return
    for node in nodes:
        if not isinstance(node, dict) or not node.get("id"):
            continue
        state = ReviewThreadState(
            thread_id=str(node["id"]),
            is_resolved=bool(node.get("isResolved")),
            is_outdated=bool(node.get("isOutdated")),
        )
        comments_conn = node.get("comments")
        comment_nodes = comments_conn.get("nodes") if isinstance(comments_conn, dict) else None
        if not isinstance(comment_nodes, list):
            continue
        for comment in comment_nodes:
            if isinstance(comment, dict) and isinstance(db_id := comment.get("databaseId"), int):
                comment_map[db_id] = state


def fetch_review_thread_states(
    repo: str,
    pr_number: int,
    *,
    which_fn: Callable[[str], str | None] | None = None,
    run_fn: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> dict[int, ReviewThreadState]:
    """Query GraphQL `reviewThreads` and map inline comment `databaseId` to `ReviewThreadState`."""
    owner, name = repo.split("/", 1)
    comment_map: dict[int, ReviewThreadState] = {}
    cursor: str | None = None

    while True:
        # Use raw `-f` for string variables so numeric/boolean-looking logins never coerce types.
        args = [
            "api",
            "graphql",
            "-f",
            f"query={REVIEW_THREADS_QUERY}",
            "-f",
            f"owner={owner}",
            "-f",
            f"name={name}",
            "-F",
            f"pr={pr_number}",
        ]
        if cursor is not None:
            args.extend(["-f", f"after={cursor}"])
        stdout = run_gh_command(
            args,
            timeout_s=DEFAULT_GH_TIMEOUT_S,
            error_context="gh api graphql failed",
            which_fn=which_fn,
            run_fn=run_fn,
        )
        try:
            payload = json.loads(stdout)
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"Invalid GraphQL JSON payload from 'gh api graphql': {exc}") from exc
        if not isinstance(payload, dict):
            raise RuntimeError(f"Unexpected GraphQL payload type: {type(payload).__name__}")
        if g_errors := payload.get("errors"):
            raise RuntimeError(f"gh api graphql returned errors: {g_errors}")
        pr_node = ((payload.get("data") or {}).get("repository") or {}).get("pullRequest") or {}
        conn = pr_node.get("reviewThreads") or {}
        _record_thread_nodes(conn, comment_map)
        page_info = conn.get("pageInfo") or {}
        if not page_info.get("hasNextPage"):
            break
        cursor = str(page_info.get("endCursor") or "")
        if not cursor:
            raise RuntimeError(
                "GraphQL reviewThreads pagination returned hasNextPage=True with empty endCursor"
            )
    return comment_map


def _inline_bucket_key(
    entry: dict[str, object], t_state: ReviewThreadState | None
) -> str:
    """Compute grouping key by GraphQL thread ID first, then root reply parent ID."""
    if t_state is not None:
        return f"thread:{t_state.thread_id}"
    reply_parent = entry.get("in_reply_to_id")
    if isinstance(reply_parent, int):
        return f"root:{reply_parent}"
    return f"root:{entry.get('id')}"


def _build_grouped_inline_items(
    entries: list[dict[str, object]],
    thread_states: dict[int, ReviewThreadState],
    *,
    include_bots: bool,
    include_resolved: bool,
    since_dt: datetime | None,
) -> list[FeedbackItem]:
    """Group inline comments by GraphQL thread ID (or root reply ID) into typed `FeedbackItem`s."""
    groups: dict[str, list[tuple[dict[str, object], ReviewThreadState | None]]] = {}
    for entry in entries:
        if visible_entry_body_and_user(entry, include_bots) is None:
            continue
        comment_id = entry.get("id")
        t_state = thread_states.get(comment_id) if isinstance(comment_id, int) else None
        if not include_resolved and t_state is not None and t_state.is_resolved:
            continue
        groups.setdefault(_inline_bucket_key(entry, t_state), []).append((entry, t_state))

    items: list[FeedbackItem] = []
    for bucket in groups.values():
        bucket.sort(key=_thread_sort_key)
        root_entry, root_state = bucket[0]
        last_ts = entry_timestamp(bucket[-1][0])
        # Filter on the thread's latest activity after grouping so open threads surface new replies.
        if not passes_since(last_ts, since_dt):
            continue
        item = build_base_item(
            root_entry,
            FeedbackSource.INLINE,
            str(root_entry.get("body") or "").strip(),
            extract_user_map(root_entry),
        )
        replies = [
            FeedbackReply(
                id=rep_id if isinstance(rep_id := rep_entry.get("id"), int) else None,
                source=FeedbackSource.INLINE,
                author=author_login(extract_user_map(rep_entry)),
                created_at=entry_timestamp(rep_entry),
                body=str(rep_entry.get("body") or "").strip(),
            )
            for rep_entry, _ in bucket[1:]
        ]
        item.replies = replies
        item.last_activity_at = last_ts
        item.last_author = replies[-1].author if replies else item.author
        if root_state is not None:
            item.thread_id = root_state.thread_id
            item.is_resolved = root_state.is_resolved
            item.is_outdated = root_state.is_outdated
        items.append(item)
    return items


def _collect_resolved_roots(
    review_entries: list[dict[str, object]], issue_entries: list[dict[str, object]]
) -> set[int]:
    """Resolve root comment/review IDs using state-comment overrides and body markers."""
    state_overrides: dict[int, bool] = {}
    for entry in issue_entries:
        if m := PREVIEW_STATE_RE.search(str(entry.get("body") or "")):
            state_overrides[int(m.group(1))] = m.group(2) == "1"

    resolved_roots: set[int] = {rid for rid, flag in state_overrides.items() if flag}
    for entry in (*review_entries, *issue_entries):
        cid = entry.get("id")
        if (
            isinstance(cid, int)
            and cid not in state_overrides
            and PREVIEW_RESOLVED_RE.search(str(entry.get("body") or ""))
        ):
            resolved_roots.add(cid)
    return resolved_roots


def _attach_grouped_replies(
    roots: list[FeedbackItem],
    roots_by_id: dict[int, FeedbackItem],
    replies_by_parent: dict[int, list[FeedbackItem]],
    skipped_reviews: set[int],
    since_dt: datetime | None,
) -> None:
    """Attach preview-anchored replies onto parent roots and keep unparented replies visible."""
    for parent_id, rep_items in replies_by_parent.items():
        if parent_id in skipped_reviews:
            continue
        parent = roots_by_id.get(parent_id)
        if parent is None:
            for rep in rep_items:
                if passes_since(rep.created_at, since_dt):
                    roots.append(rep)
            continue
        for rep in rep_items:
            parent.replies.append(
                FeedbackReply(
                    id=rep.id,
                    source=rep.source,
                    author=rep.author,
                    created_at=rep.created_at,
                    body=rep.body,
                )
            )
            if rep.created_at:
                parent.last_activity_at = rep.created_at
            parent.last_author = rep.author


def _collect_conv_and_review_items(
    review_entries: list[dict[str, object]],
    issue_entries: list[dict[str, object]],
    *,
    include_bots: bool,
    include_resolved: bool,
    since_dt: datetime | None,
    after_review_id: int | None,
) -> list[FeedbackItem]:
    """Collect PR review bodies and issue comments while grouping preview replies onto parents."""
    resolved_roots = _collect_resolved_roots(review_entries, issue_entries)
    roots: list[FeedbackItem] = []
    roots_by_id: dict[int, FeedbackItem] = {}
    replies_by_parent: dict[int, list[FeedbackItem]] = {}
    skipped_reviews: set[int] = set()

    streams = ((FeedbackSource.REVIEW, review_entries), (FeedbackSource.ISSUE, issue_entries))
    for source, raw_entries in streams:
        for entry in raw_entries:
            visible = visible_entry_body_and_user(entry, include_bots)
            if visible is None:
                continue
            body, user = visible
            if PREVIEW_STATE_RE.search(body):
                continue
            comment_id = entry.get("id")
            if (
                source == FeedbackSource.REVIEW
                and after_review_id is not None
                and isinstance(comment_id, int)
                and comment_id <= after_review_id
            ):
                skipped_reviews.add(comment_id)
                continue
            reply_m = PREVIEW_REPLY_RE.search(body)
            parent_id = int(reply_m.group(1)) if reply_m else None
            is_marked_resolved = (
                (isinstance(comment_id, int) and comment_id in resolved_roots)
                or (parent_id is not None and parent_id in resolved_roots)
            )
            if not include_resolved and is_marked_resolved:
                continue
            item = build_base_item(entry, source, body, user)
            item.is_resolved = is_marked_resolved
            if parent_id is not None:
                replies_by_parent.setdefault(parent_id, []).append(item)
            else:
                roots.append(item)
                if isinstance(comment_id, int):
                    roots_by_id[comment_id] = item

    _attach_grouped_replies(roots, roots_by_id, replies_by_parent, skipped_reviews, since_dt)
    return [item for item in roots if passes_since(item.last_activity_at or item.created_at, since_dt)]


def normalize_pr_feedback(
    repo: str,
    pr_number: int,
    *,
    include_bots: bool = False,
    include_resolved: bool = False,
    since: str | None = None,
    after_review_id: int | None = None,
    which_fn: Callable[[str], str | None] | None = None,
    run_fn: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> list[FeedbackItem]:
    """Collect and normalize grouped inline threads, review bodies, and PR issue comments."""
    since_dt = parse_iso_timestamp(since) if since is not None else None
    thread_states = fetch_review_thread_states(repo, pr_number, which_fn=which_fn, run_fn=run_fn)
    inline_entries = fetch_gh_json(
        f"repos/{repo}/pulls/{pr_number}/comments", which_fn=which_fn, run_fn=run_fn
    )
    review_entries = fetch_gh_json(
        f"repos/{repo}/pulls/{pr_number}/reviews", which_fn=which_fn, run_fn=run_fn
    )
    issue_entries = fetch_gh_json(
        f"repos/{repo}/issues/{pr_number}/comments", which_fn=which_fn, run_fn=run_fn
    )
    items = _build_grouped_inline_items(
        inline_entries,
        thread_states,
        include_bots=include_bots,
        include_resolved=include_resolved,
        since_dt=since_dt,
    )
    items.extend(
        _collect_conv_and_review_items(
            review_entries,
            issue_entries,
            include_bots=include_bots,
            include_resolved=include_resolved,
            since_dt=since_dt,
            after_review_id=after_review_id,
        )
    )
    return items


def reaction_target_endpoint(repo: str, item: FeedbackItem) -> str | None:
    """Return the GitHub Reactions API endpoint for the latest human message in `item`, or `None`."""
    target_source = item.source
    target_id = item.id

    if item.replies:
        latest = item.replies[-1]
        if is_agent_authored_comment(latest.body):
            return None
        target_id = latest.id
        target_source = latest.source
    elif is_agent_authored_comment(item.body):
        return None

    if target_id is None:
        return None
    if target_source == FeedbackSource.INLINE:
        return f"repos/{repo}/pulls/comments/{target_id}/reactions"
    if target_source == FeedbackSource.ISSUE:
        return f"repos/{repo}/issues/comments/{target_id}/reactions"
    return None


def ack_feedback_eyes(
    repo: str,
    items: Sequence[FeedbackItem],
    *,
    which_fn: Callable[[str], str | None] | None = None,
    run_fn: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> int:
    """Post idempotent GitHub `eyes` pickup reactions onto newly harvested human comments."""
    require_gh_bin(which_fn=which_fn)
    acked = 0
    for item in items:
        endpoint = reaction_target_endpoint(repo, item)
        if endpoint is None:
            continue
        run_gh_command(
            ["api", "-X", "POST", endpoint, "-f", "content=eyes"],
            timeout_s=DEFAULT_GH_TIMEOUT_S,
            error_context=f"gh api '{endpoint}' reaction failed",
            which_fn=which_fn,
            run_fn=run_fn,
        )
        acked += 1
    return acked
