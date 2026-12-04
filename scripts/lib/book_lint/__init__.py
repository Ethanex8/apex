"""Public exports for modular textbook, widget, skill, and rubric validation.

Purpose:
  Provide a cohesive internal library boundary for `scripts/check_book.py` and `build.py`
  without circular dependencies on top-level CLI scripts.

Usage:
  from lib.book_lint import validate_chapters, validate_skills, validate_widgets

Invariants:
  - Pure stdlib-only with zero PyYAML or third-party dependencies.
"""

from __future__ import annotations

from lib.book_lint.chapters import validate_chapters
from lib.book_lint.config import ChapterValidationResult, SkillValidationResult
from lib.book_lint.widgets_and_skills import (
    validate_docs_skill_refs,
    validate_gemini_rules,
    validate_skills,
    validate_widgets,
)

__all__ = [
    "ChapterValidationResult",
    "SkillValidationResult",
    "validate_chapters",
    "validate_docs_skill_refs",
    "validate_gemini_rules",
    "validate_skills",
    "validate_widgets",
]
