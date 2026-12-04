"""Typed PR review comment normalization, Markdown rendering, and live polling watcher.

Purpose:
  Provide structured `FeedbackItem` / `FeedbackReply` dataclasses, GraphQL and REST
  thread grouping, idempotent eye-reaction pickup, Markdown checklist rendering,
  and idle-bounded PR feedback polling for `harvest_feedback.py` and `watch_pr_feedback.py`.

Usage:
  from lib.feedback import normalize_pr_feedback, format_feedback_markdown, ack_feedback_eyes
  from lib.feedback import watch_pr_until_feedback

Invariants:
  - Pure Python stdlib-only using `gh` CLI wrappers from `lib.github_api`.
  - Every feedback record uses strongly typed dataclasses (`FeedbackItem` / `FeedbackReply`).
"""

from lib.feedback.models import (
    PREVIEW_COMMENT_MARKER,
    FeedbackItem,
    FeedbackReply,
    FeedbackSnapshot,
    PrCloseState,
    ReviewThreadState,
    extract_preview_location,
    is_agent_authored_comment,
    parse_iso_timestamp,
)
from lib.feedback.normalize import (
    ack_feedback_eyes,
    fetch_review_thread_states,
    normalize_pr_feedback,
)
from lib.feedback.render import format_feedback_markdown
from lib.feedback.watch import (
    DEFAULT_MAX_CONSECUTIVE_ERRORS,
    DEFAULT_MAX_DURATION_S,
    DEFAULT_POLL_INTERVAL_S,
    capture_snapshot,
    extract_comment_keys,
    find_new_activity,
    watch_pr_until_feedback,
)

__all__ = [
    "DEFAULT_MAX_CONSECUTIVE_ERRORS",
    "DEFAULT_MAX_DURATION_S",
    "DEFAULT_POLL_INTERVAL_S",
    "PREVIEW_COMMENT_MARKER",
    "FeedbackItem",
    "FeedbackReply",
    "FeedbackSnapshot",
    "PrCloseState",
    "ReviewThreadState",
    "ack_feedback_eyes",
    "capture_snapshot",
    "extract_comment_keys",
    "extract_preview_location",
    "fetch_review_thread_states",
    "find_new_activity",
    "format_feedback_markdown",
    "is_agent_authored_comment",
    "normalize_pr_feedback",
    "parse_iso_timestamp",
    "watch_pr_until_feedback",
]
