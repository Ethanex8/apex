"""Typed dataclasses, marker codecs, and timestamp parsers for PR feedback streams.

Purpose:
  Model GitHub inline review threads, top-level review summaries, issue comments,
  preview-anchor HTML comments, and PR close states with zero dynamic dict casting.

Usage:
  from lib.feedback.models import FeedbackItem, FeedbackReply, extract_preview_location

Invariants:
  - Preview HTML marker stripping always clears `loc`, `resolved`, and `reply-to` tags.
  - Timestamps without a zone normalize to UTC before chronological comparison.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime

from lib.enums import FeedbackSource
from lib.github_api import UNKNOWN_AUTHOR, author_login, extract_user_map, is_bot_account

PREVIEW_COMMENT_MARKER = "<!-- apex-book-preview -->"
PREVIEW_LOC_RE = re.compile(
    r"<!--\s*apex-preview-loc:\s*path=([^\s>]+?)(?:\s+line=(\d+)(?:-\d+)?)?\s*-->"
)
PREVIEW_RESOLVED_RE = re.compile(r"<!--\s*apex-preview-resolved:\s*1\s*-->")
PREVIEW_REPLY_RE = re.compile(r"<!--\s*apex-preview-reply-to:\s*(\d+)\s*-->")
PREVIEW_STATE_RE = re.compile(r"<!--\s*apex-preview-state:\s*root=(\d+)\s+resolved=(0|1)\s*-->")
AGENT_ATTR_PREFIX_RE = re.compile(
    r"^\s*(?:🤖\s*)?(?:\*\*\s*)?\[Antigravity\]\s*(?:\*\*)?(?:[:\-—]\s*)?",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ReviewThreadState:
    """GraphQL thread identity and resolution status for an inline PR comment."""

    thread_id: str
    is_resolved: bool
    is_outdated: bool


@dataclass(frozen=True)
class FeedbackReply:
    """Single reply attached to a root PR comment, review, or issue thread."""

    id: int | None
    source: FeedbackSource
    author: str
    created_at: str
    body: str

    def to_dict(self) -> dict[str, object]:
        """Serialize reply metadata into a JSON-compatible dictionary."""
        out: dict[str, object] = {
            "id": self.id,
            "author": self.author,
            "created_at": self.created_at,
            "body": self.body,
        }
        if self.source != FeedbackSource.INLINE:
            out["source"] = self.source.value
        return out


@dataclass
class FeedbackItem:
    """Normalized PR feedback root item with grouped replies and resolution flags."""

    id: int | None
    source: FeedbackSource
    author: str
    path: str | None
    line: int | None
    diff_hunk: str | None
    url: str | None
    created_at: str
    body: str
    last_activity_at: str
    last_author: str
    replies: list[FeedbackReply] = field(default_factory=list)
    thread_id: str | None = None
    is_resolved: bool = False
    is_outdated: bool = False

    def to_dict(self) -> dict[str, object]:
        """Serialize item into the canonical `--out` JSON schema expected by consumers."""
        payload: dict[str, object] = {
            "id": self.id,
            "source": self.source.value,
            "author": self.author,
            "path": self.path,
            "line": self.line,
            "diff_hunk": self.diff_hunk,
            "url": self.url,
            "created_at": self.created_at,
            "body": self.body,
            "last_activity_at": self.last_activity_at,
            "replies": [reply.to_dict() for reply in self.replies],
            "reply_count": len(self.replies),
            "last_author": self.last_author,
        }
        if self.thread_id is not None:
            payload["thread_id"] = self.thread_id
            payload["is_resolved"] = self.is_resolved
            payload["is_outdated"] = self.is_outdated
        elif self.is_resolved:
            payload["is_resolved"] = True
        return payload


@dataclass(frozen=True)
class FeedbackSnapshot:
    """Immutable baseline of PR comment/reply keys and submitted human review IDs."""

    comment_keys: frozenset[str]
    review_ids: frozenset[int]


@dataclass(frozen=True)
class PrCloseState:
    """Immutable PR closure state indicating whether the PR closed or merged."""

    closed: bool
    merged: bool


def parse_iso_timestamp(raw: str) -> datetime:
    """Parse an ISO-8601 timestamp string into an aware UTC `datetime`."""
    cleaned = raw.strip()
    if not cleaned:
        raise ValueError("Timestamp cannot be empty")
    normalized = cleaned[:-1] + "+00:00" if cleaned.endswith(("Z", "z")) else cleaned
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def entry_timestamp(entry: dict[str, object]) -> str:
    """Extract ISO timestamp string (`created_at` or `submitted_at`) if present."""
    raw = entry.get("created_at") or entry.get("submitted_at") or ""
    return str(raw).strip()


def passes_since(ts_str: str, since_dt: datetime | None) -> bool:
    """Return True when `since_dt` is unset, timestamp is absent, or timestamp >= `since_dt`."""
    # Fail open when an item lacks a timestamp so undated records are never dropped silently.
    if since_dt is None or not ts_str:
        return True
    return parse_iso_timestamp(ts_str) >= since_dt


def is_skipped_bot(user: dict[str, object], body: str, include_bots: bool) -> bool:
    """Return True when automated bot or preview banner noise should be skipped."""
    if include_bots:
        return False
    return is_bot_account(user) or PREVIEW_COMMENT_MARKER in body


def visible_entry_body_and_user(
    entry: dict[str, object], include_bots: bool
) -> tuple[str, dict[str, object]] | None:
    """Return `(body, user)` for non-empty visible comments, or `None` if blank or skipped bot noise."""
    body = str(entry.get("body") or "").strip()
    if not body:
        return None
    user = extract_user_map(entry)
    if is_skipped_bot(user, body, include_bots):
        return None
    return body, user


def extract_preview_location(body: str) -> tuple[str | None, int | None]:
    """Parse optional `<!-- apex-preview-loc: path=... line=... -->` metadata from `body`."""
    match = PREVIEW_LOC_RE.search(body)
    if match is None:
        return None, None
    parsed_line = int(match.group(2)) if match.group(2) else None
    return match.group(1), parsed_line


def strip_preview_markers(body: str) -> str:
    """Strip internal preview anchor, resolution, and reply-to HTML comments from `body`."""
    cleaned = PREVIEW_LOC_RE.sub("", body)
    cleaned = PREVIEW_RESOLVED_RE.sub("", cleaned)
    return PREVIEW_REPLY_RE.sub("", cleaned).strip()


def is_agent_authored_comment(body: str) -> bool:
    """Return True when `body` carries the leading Antigravity agent attribution tag."""
    return bool(AGENT_ATTR_PREFIX_RE.match(strip_preview_markers(body)))


def _coerce_optional_int(val: object) -> int | None:
    """Return `val` when it is a plain `int` (excluding `bool`), else `None`."""
    return val if isinstance(val, int) and not isinstance(val, bool) else None


def _coerce_optional_str(val: object) -> str | None:
    """Return `str(val)` when non-empty/non-None, else `None`."""
    return str(val) if isinstance(val, str) and val else None


def build_base_item(
    entry: dict[str, object],
    source: FeedbackSource,
    body: str,
    user: dict[str, object],
) -> FeedbackItem:
    """Construct a `FeedbackItem` from a GitHub comment or review payload."""
    fallback_path, fallback_line = extract_preview_location(body)
    created_at = entry_timestamp(entry)
    author = author_login(user) if user else UNKNOWN_AUTHOR
    return FeedbackItem(
        id=_coerce_optional_int(entry.get("id")),
        source=source,
        author=author,
        path=_coerce_optional_str(entry.get("path")) or fallback_path,
        line=_coerce_optional_int(entry.get("line"))
        or _coerce_optional_int(entry.get("original_line"))
        or fallback_line,
        diff_hunk=_coerce_optional_str(entry.get("diff_hunk")),
        url=_coerce_optional_str(entry.get("html_url")),
        created_at=created_at,
        body=strip_preview_markers(body),
        last_activity_at=created_at,
        last_author=author,
    )
