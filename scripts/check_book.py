#!/usr/bin/env python3
"""Validate textbook chapters, Vue SVG widgets, rubrics/skills, and GEMINI rules.

Purpose:
  Thin CLI entrypoint delegating textbook chapter validation, Vue SVG font checks,
  skill/rubric/GEMINI budget enforcement, and anchor sync verification to `lib.book_lint`.

Usage:
  python3 scripts/check_book.py

Outputs:
  Prints summary counts of validated chapters, anchors, and skills; exits 1 on violations.
"""

from __future__ import annotations

import argparse
import sys

from lib.book_lint import (
    ChapterValidationResult,
    SkillValidationResult,
    validate_chapters,
    validate_docs_skill_refs,
    validate_gemini_rules,
    validate_skills,
    validate_widgets,
)
from lib.book_lint.config import REQUIRED_CALIBRATED_SKILLS
from lib.cli import print_error_list
from lib.paths import ROOT_DIR

__all__ = [
    "REQUIRED_CALIBRATED_SKILLS",
    "ROOT_DIR",
    "ChapterValidationResult",
    "SkillValidationResult",
    "main",
    "validate_chapters",
    "validate_docs_skill_refs",
    "validate_gemini_rules",
    "validate_skills",
    "validate_widgets",
]


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for textbook, widget, skill, and GEMINI rule validation."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.parse_args([] if argv is None else argv)

    warnings: list[str] = []
    result = validate_chapters(ROOT_DIR, warnings=warnings)
    errors = list(result.errors)
    errors.extend(validate_widgets(ROOT_DIR))
    skill_result = validate_skills(ROOT_DIR)
    errors.extend(skill_result.errors)
    errors.extend(validate_docs_skill_refs(ROOT_DIR))
    errors.extend(validate_gemini_rules(ROOT_DIR))
    for warn in warnings:
        print(f"WARNING: {warn}", file=sys.stderr)
    if errors:
        return print_error_list("Textbook validation FAILED:", errors)
    print(
        f"OK: Validated {result.chapter_count} textbook chapter(s), {result.anchor_count} code/file anchor(s), "
        f"and {skill_result.skill_count} skill(s) with zero drift."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
