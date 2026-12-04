#!/usr/bin/env python3
"""Compile book-ordered structural indexes and cross-chapter ledgers for Apex chapters.

Purpose:
  Thin CLI entrypoint generating `docs/CHAPTER_INDEX.md` and `docs/BOOK_LEDGER.md`
  deterministically via `lib.chapter_index`.

Usage:
  python3 scripts/chapter_index.py
  python3 scripts/build.py

Outputs:
  Writes or returns formatted Markdown for `docs/CHAPTER_INDEX.md` and `docs/BOOK_LEDGER.md`.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from lib.chapter_index import (
    discover_chapters_in_book_order,
    render_book_ledger_md,
    render_chapter_index_md,
)
from lib.paths import (
    BOOK_LEDGER_MD_PATH,
    CHAPTER_INDEX_MD_PATH,
    ROOT_DIR,
    relativize_path,
    resolve_root,
)

__all__ = [
    "discover_chapters_in_book_order",
    "main",
    "render_book_ledger_md",
    "render_chapter_index_md",
]


def main(
    argv: list[str] | None = None,
    *,
    root_dir: Path | None = None,
    index_path: Path | None = None,
    ledger_path: Path | None = None,
) -> int:
    """Regenerate `docs/CHAPTER_INDEX.md` and `docs/BOOK_LEDGER.md` and print summaries."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.parse_args([] if argv is None else argv)

    resolved_root = resolve_root(root_dir, ROOT_DIR)
    target_idx = index_path or (
        resolved_root / "docs" / "CHAPTER_INDEX.md"
        if root_dir is not None
        else CHAPTER_INDEX_MD_PATH
    )
    target_ledger = ledger_path or (
        resolved_root / "docs" / "BOOK_LEDGER.md" if root_dir is not None else BOOK_LEDGER_MD_PATH
    )
    rendered_idx = render_chapter_index_md(resolved_root)
    rendered_ledger = render_book_ledger_md(resolved_root)
    target_idx.parent.mkdir(parents=True, exist_ok=True)
    target_ledger.parent.mkdir(parents=True, exist_ok=True)
    target_idx.write_text(rendered_idx, encoding="utf-8")
    target_ledger.write_text(rendered_ledger, encoding="utf-8")
    print(
        f"OK: Generated {relativize_path(target_idx, resolved_root)} ({len(rendered_idx.splitlines())} lines) "
        f"and {relativize_path(target_ledger, resolved_root)} ({len(rendered_ledger.splitlines())} lines)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
