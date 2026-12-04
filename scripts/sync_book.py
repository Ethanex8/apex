#!/usr/bin/env python3
"""Synchronize textbook transclusions, code links, and file line-count badges.

Purpose:
  Thin CLI entrypoint delegating textbook anchor/link synchronization and git
  prose-impact checks to `lib.book_sync`.

Usage:
  python3 scripts/sync_book.py                       # Update chapters in-place
  python3 scripts/sync_book.py --check               # Fail non-zero on any drift
  python3 scripts/sync_book.py --prose-impact main   # Report edited transclusions

Outputs:
  In write mode, updates `systems/*/chapters/*.md` cleanly on disk and exits 0.
  In `--check` mode, makes zero edits and exits 1 if any chapter has drift or errors.
"""

from __future__ import annotations

import argparse
import sys

from lib.book_sync import (
    LINE_FRAG_RE,
    MD_LINK_RE,
    SYNC_DIRECTIVE_RE,
    LinkRewrite,
    detect_prose_impact,
    format_label_lines,
    format_line_fragment,
    infer_implicit_symbol,
    is_inside_outer_backticks,
    parse_anchor_title,
    sync_all_chapters,
    sync_chapter_text,
)
from lib.cli import print_error_list
from lib.paths import ROOT_DIR, relativize_path

__all__ = [
    "LINE_FRAG_RE",
    "MD_LINK_RE",
    "ROOT_DIR",
    "SYNC_DIRECTIVE_RE",
    "LinkRewrite",
    "detect_prose_impact",
    "format_label_lines",
    "format_line_fragment",
    "infer_implicit_symbol",
    "is_inside_outer_backticks",
    "main",
    "parse_anchor_title",
    "sync_all_chapters",
    "sync_chapter_text",
]


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for `--check`, in-place sync, and `--prose-impact` checks."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check that all chapter transclusions, code links, and badges are synced.",
    )
    parser.add_argument(
        "--prose-impact",
        metavar="BASE_REF",
        help="Report chapter headings whose transcluded code was modified vs. git BASE_REF.",
    )
    args = parser.parse_args([] if argv is None else argv)

    if args.prose_impact:
        try:
            impacts = detect_prose_impact(args.prose_impact, ROOT_DIR)
        except RuntimeError as exc:
            print(f"Prose impact check FAILED: {exc}", file=sys.stderr)
            return 1
        if impacts:
            print(f"PROSE IMPACT vs {args.prose_impact} ({len(impacts)} transclusion(s)):")
            for item in impacts:
                print(f"  - {item}")
        else:
            print(f"OK: No transcluded implementation lines modified vs {args.prose_impact}.")
        return 0

    changed, errors = sync_all_chapters(ROOT_DIR, check_only=args.check)
    if errors:
        return print_error_list("Textbook sync FAILED:", errors)

    if args.check and changed:
        return print_error_list(
            "Textbook sync drift detected:",
            [f"{relativize_path(ch, ROOT_DIR)} (run 'python3 scripts/sync_book.py')" for ch in changed],
        )

    if changed:
        print(f"OK: Synchronized {len(changed)} textbook chapter(s).")
    else:
        print("OK: All textbook chapters are already synchronized.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
