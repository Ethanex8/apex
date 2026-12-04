"""Shared Markdown patterns, YAML frontmatter splitter, and fence/math state scanner.

Purpose:
  Provide CommonMark §4.5 fence-length tracking, `$$` display-math state tracking,
  YAML frontmatter parsing, and shared Markdown regexes across chapter validators,
  book indexes, rubric calibration, and review shard planners.

Usage:
  from lib.markdown import H1_RE, H2_RE, iter_markdown_lines, split_yaml_frontmatter

Invariants:
  - Pure Python stdlib-only with zero PyYAML or third-party dependencies.
  - Backtick closing fences reject non-empty info strings per CommonMark §4.5.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass

H1_RE = re.compile(r"^#\s+(.+)$")
H2_RE = re.compile(r"^##\s+(.+)$")
H3_RE = re.compile(r"^###\s+(.+)$")
FENCE_OPEN_RE = re.compile(r"^(`{3,}|~{3,})(.*)$")

# Match an even (0 or 2) run of preceding backslashes so `\$` and `\\\$` stay escaped while `\\$math$` matches.
_UNESCAPED_DOLLAR_PREFIX = r"(?:(?<!\\)|(?<=[^\\]\\\\)|(?<=^\\\\))"
INLINE_MATH_RE = re.compile(
    rf"{_UNESCAPED_DOLLAR_PREFIX}\$\$(?:\\.|[^$])*?(?:(?<!\\)|(?<=[^\\]\\\\))\$\$"
    rf"|{_UNESCAPED_DOLLAR_PREFIX}\$(?:\\.|[^$\\])*?(?:(?<!\\)|(?<=[^\\]\\\\))\$"
)

# Require leading non-backslash/alnum boundary on variables so `\sum_{...}` / `\log_2` are not clipped.
_LATEX_SUB_SUPER = (
    r"(?:_\{(?:[^{}]|\{[^{}]*\})+\}|_[A-Za-z0-9]+)"
    r"(?:\^(?:\{(?:[^{}]|\{[^{}]*\})+\}|[A-Za-z0-9]+))?"
)
_LATEX_GREEK_CMD = (
    r"\\(?:[Aa]lpha|[Bb]eta|[Gg]amma|[Dd]elta|[Ee]psilon|[Zz]eta|[Ee]ta|[Tt]heta|"
    r"[Ii]ota|[Kk]appa|[Ll]ambda|[Mm]u|[Nn]u|[Xx]i|[Pp]i|[Rr]ho|[Ss]igma|[Tt]au|"
    r"[Uu]psilon|[Pp]hi|[Cc]hi|[Pp]si|[Oo]mega)"
)
MATH_SYMBOL_RE = re.compile(
    rf"\\operatorname\{{[A-Za-z0-9_]+\}}"
    rf"|\\(?:land|lor|lnot|oplus|gcd|lfloor|rfloor|lceil|rceil|pmod|bmod)\b"
    rf"|{_LATEX_GREEK_CMD}{_LATEX_SUB_SUPER}"
    rf"|(?<![\\A-Za-z0-9])[A-Za-z][A-Za-z0-9]*{_LATEX_SUB_SUPER}"
)
VUE_TAG_RE = re.compile(r"^<([A-Z][A-Za-z0-9]*)(?:\s*/>|\s|>).*$")
TRANSCLUDE_SLICE_RE = re.compile(
    r"^<<<\s+(@/[^\s{#\[]+|\.\.?/[^\s{#\[]+)(?:#L(\d+)(?:-L?(\d+))?)?"
)
INLINE_CODE_SPAN_RE = re.compile(r"(`+)((?:\\.|.)*?)\1")
IDENT_CODE_SPAN_RE = re.compile(r"`([A-Za-z_][A-Za-z0-9_]{2,})`")
LEDGER_CODE_SPAN_RE = re.compile(r"`([^`\n]+)`")
TERM_BOLD_RE = re.compile(r"\*\*([A-Za-z0-9][^*\n|]{1,48})\*\*")
LEDGER_BOLD_RE = re.compile(r"\*\*([^*\n]{2,60})\*\*")


@dataclass(frozen=True)
class FrontmatterSplit:
    """Leading YAML `---` frontmatter lines and trailing Markdown body lines."""

    frontmatter_lines: tuple[str, ...]
    body_lines: tuple[str, ...]
    body_start_idx: int


@dataclass(frozen=True)
class MarkdownLine:
    """Single Markdown line annotated with fence-length-aware code and `$$` math state."""

    line_no: int
    raw: str
    stripped: str
    in_fence: bool
    fence_toggled: bool
    in_math: bool
    math_toggled: bool


def split_yaml_frontmatter(lines: Sequence[str]) -> FrontmatterSplit | None:
    """Split a closed leading `---` YAML frontmatter block, or return `None` if absent/unclosed."""
    if not lines or lines[0].strip() != "---":
        return None
    close_idx = next((i for i, ln in enumerate(lines[1:], start=1) if ln.strip() == "---"), None)
    if close_idx is None:
        return None
    return FrontmatterSplit(
        frontmatter_lines=tuple(lines[1:close_idx]),
        body_lines=tuple(lines[close_idx + 1 :]),
        body_start_idx=close_idx + 1,
    )


def parse_frontmatter_dict(text: str, rel_path: str) -> tuple[dict[str, str], str]:
    """Parse key/value pairs from closed YAML frontmatter and return `(meta, stripped_body)`."""
    lines = text.splitlines()
    split = split_yaml_frontmatter(lines)
    if split is None:
        if len(lines) < 3 or lines[0].strip() != "---":
            raise ValueError(f"File '{rel_path}' missing YAML frontmatter '---'")
        raise ValueError(f"File '{rel_path}' has unclosed frontmatter")
    meta: dict[str, str] = {}
    for ln in split.frontmatter_lines:
        if ":" in ln:
            k, v = ln.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta, "\n".join(split.body_lines).strip()


def update_fence_state(
    stripped: str, active_fence: tuple[str, int] | None
) -> tuple[tuple[str, int] | None, bool]:
    """Track fenced code block boundaries supporting arbitrary backtick/tilde lengths."""
    fm = FENCE_OPEN_RE.match(stripped)
    if not fm:
        return active_fence, False
    marker, info = fm.groups()
    if active_fence is None:
        # CommonMark §4.5: backtick fence info strings cannot contain backticks (prevents `` ```foo``` `` false opens).
        if marker[0] == "`" and "`" in info:
            return active_fence, False
        return (marker[0], len(marker)), True
    # CommonMark §4.5: closing fence must match char, be at least as long as opener, and carry no info string.
    if marker[0] == active_fence[0] and len(marker) >= active_fence[1] and not info.strip():
        return None, True
    return active_fence, False


def iter_markdown_lines(
    lines: Sequence[str], *, start_line: int = 1, track_math: bool = False
) -> Iterator[MarkdownLine]:
    """Yield `MarkdownLine` entries tracking fence-length-aware code blocks and optional `$$` math."""
    active_fence: tuple[str, int] | None = None
    in_math = False
    for idx, raw in enumerate(lines, start=start_line):
        stripped = raw.strip()
        active_fence, fence_toggled = update_fence_state(stripped, active_fence)
        in_fence = active_fence is not None
        math_toggled = False
        if track_math and not fence_toggled and not in_fence and stripped == "$$":
            in_math = not in_math
            math_toggled = True
        yield MarkdownLine(
            line_no=idx,
            raw=raw,
            stripped=stripped,
            in_fence=in_fence,
            fence_toggled=fence_toggled,
            in_math=in_math,
            math_toggled=math_toggled,
        )
