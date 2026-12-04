"""Book-ordered structural indexing and cross-chapter continuity ledger library.

Purpose:
  Extract section spans, novel terms/symbols, Vue widget tags, and downstream
  consumers from Apex chapters, and render `docs/CHAPTER_INDEX.md` plus
  `docs/BOOK_LEDGER.md` in canonical `roadmap.yaml` book order.

Usage:
  from lib.chapter_index import discover_chapters_in_book_order, render_book_ledger_md, render_chapter_index_md

Invariants:
  - Pure Python stdlib-only using `lib.markdown` and `lib.roadmap_parser`.
  - Section order preserves canonical `roadmap.yaml` `book.parts` chapter order first.
"""

from lib.chapter_index.extract import (
    ChapterInventory,
    ChapterMeta,
    SubsectionMeta,
    build_chapter_meta,
    discover_chapters_in_book_order,
)
from lib.chapter_index.render import (
    format_markdown_cell,
    render_book_ledger_md,
    render_chapter_index_md,
    truncate_label,
)

__all__ = [
    "ChapterInventory",
    "ChapterMeta",
    "SubsectionMeta",
    "build_chapter_meta",
    "discover_chapters_in_book_order",
    "format_markdown_cell",
    "render_book_ledger_md",
    "render_chapter_index_md",
    "truncate_label",
]
