"""Scoped StrEnum and IntEnum taxonomies shared across Apex automation scripts.

Purpose:
  Eliminate unvalidated string/int literals for workflow states, gate directive
  tags, rubric keys, PR feedback sources, watcher exit codes, and browser visual
  audit modes by centralizing canonical scoped enums.

Usage:
  from lib.enums import FeedbackSource, RubricKey, StepStatus, ViewportName

Invariants:
  - Every `StrEnum` member serializes directly to its canonical CLI/YAML/JSON token.
  - Adding a new gate directive, rubric key, or step status updates one single enum.
"""

from __future__ import annotations

from enum import IntEnum, StrEnum


class StepMode(StrEnum):
    """Canonical Couch-to-Silicon hardware bring-up mode for a roadmap step."""

    COUCH = "couch"
    BENCH = "bench"


class StepStatus(StrEnum):
    """Canonical lifecycle state for a step in `roadmap.yaml`."""

    PENDING = "pending"
    IN_REVIEW = "in_review"
    APPROVED = "approved"


class RubricKey(StrEnum):
    """Canonical clean-room technical writing rubric identifiers."""

    COLD_READER = "cold_reader"
    MATH_EDITOR = "math_editor"
    MACRO_CRITIC = "macro_critic"
    VISUAL_CRITIC = "visual_critic"
    DIFF_GUARDIAN = "diff_guardian"
    PACK_DIGITAL_HW = "pack_digital_hw"


class CorpusKind(StrEnum):
    """Directory classification for calibration regression corpus fixtures."""

    BAD = "bad"
    GOOD = "good"


class HeadingLevel(IntEnum):
    """Markdown section heading levels indexed in `docs/CHAPTER_INDEX.md`."""

    H2 = 2
    H3 = 3


class FeedbackSource(StrEnum):
    """Origin stream of a GitHub pull request feedback entry."""

    INLINE = "inline"
    REVIEW = "review"
    ISSUE = "issue"
    UNKNOWN = "unknown"


class WatchExitCode(IntEnum):
    """Explicit process exit codes for `watch_pr_feedback.py`."""

    OK = 0
    ERROR = 1
    TIMEOUT = 2


class ViewportName(StrEnum):
    """Named Playwright browser viewports audited by `check_visuals.py`."""

    DESKTOP = "desktop"
    MOBILE = "mobile"


class ContrastState(StrEnum):
    """Button visual/interaction states checked for WCAG 2.1 contrast."""

    IDLE = "idle"
    DARK_IDLE = "dark-idle"
    ACTIVE_HOVER = "active/hover"
    DARK_ACTIVE_HOVER = "dark-active/hover"


class BookGate(StrEnum):
    """Supported `<!-- book-gate: <name> (<reason>) -->` inline exemptions."""

    ALLOW_LONG_SLICE = "allow-long-slice"
    ALLOW_WIDE_FENCE = "allow-wide-fence"
    ALLOW_WIDE_MERMAID = "allow-wide-mermaid"
    ALLOW_ASCII_FENCE = "allow-ascii-fence"
    ALLOW_MULTI_SENTENCE_LINE = "allow-multi-sentence-line"
    ALLOW_ENUMERATIVE_PROSE = "allow-enumerative-prose"
    ALLOW_LONG_SENTENCE = "allow-long-sentence"
    ALLOW_LONG_CHAPTER = "allow-long-chapter"


class CodeGate(StrEnum):
    """Supported `# code-gate: <name> (<reason>)` inline exemptions."""

    ALLOW_LONG_DISPATCH = "allow-long-dispatch"
    ALLOW_LONG_BLOCK = "allow-long-block"
    ALLOW_TUPLE_RETURN = "allow-tuple-return"
    ALLOW_LOCAL_IMPORT = "allow-local-import"
    ALLOW_COMPOUND_ASSERT = "allow-compound-assert"
    ALLOW_TARGET_COMPILER = "allow-target-compiler"
    ALLOW_TAUTOLOGY = "allow-tautology"
