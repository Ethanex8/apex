"""Markdown checklist renderer for normalized GitHub PR feedback items.

Purpose:
  Render typed `FeedbackItem` sequences into concise, location-anchored Markdown
  checklists consumed by human calibration audits and wakeup logs.

Usage:
  from lib.feedback.render import format_feedback_markdown

Invariants:
  - Returns an explicit empty-state message when `items` is empty.
  - Emits `[thread=... root=...]` identifiers when GraphQL thread metadata is present.
"""

from __future__ import annotations

from collections.abc import Sequence

from lib.feedback.models import FeedbackItem


def _format_location(item: FeedbackItem) -> str:
    """Format file/line location label or fall back to item source name."""
    if item.path and item.line is not None:
        return f"{item.path}:{item.line}"
    if item.path:
        return item.path
    return item.source.value


def _format_status(item: FeedbackItem) -> str:
    """Format optional `(resolved; outdated; N replies, last: @author)` annotation."""
    flags: list[str] = []
    if item.is_resolved:
        flags.append("resolved")
    if item.is_outdated:
        flags.append("outdated")
    reply_count = len(item.replies)
    if reply_count > 0:
        plural = "y" if reply_count == 1 else "ies"
        flags.append(f"{reply_count} repl{plural}, last: @{item.last_author}")
    return f" ({'; '.join(flags)})" if flags else ""


def format_feedback_markdown(pr_number: int, items: Sequence[FeedbackItem]) -> str:
    """Format normalized PR feedback items into a scannable calibration checklist."""
    if not items:
        return f"No human feedback items found on PR #{pr_number}."
    lines = [f"# Harvested Feedback for PR #{pr_number} ({len(items)} item(s))", ""]
    for idx, item in enumerate(items, start=1):
        loc = _format_location(item)
        status = _format_status(item)
        ids = (
            f" [thread={item.thread_id} root={item.id}]"
            if item.thread_id
            else f" [id={item.id}]"
        )
        snippet = item.body.replace("\r\n", "\n").strip()
        lines.append(
            f"{idx}. **[{item.source.value}] `{loc}`{status}{ids}** (@{item.author}): {snippet}"
        )
    return "\n".join(lines)
