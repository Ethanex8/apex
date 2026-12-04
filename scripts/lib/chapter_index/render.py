"""Deterministic Markdown renderers for `docs/CHAPTER_INDEX.md` and `docs/BOOK_LEDGER.md`.

Purpose:
  Compile `ChapterMeta` summaries produced by `lib.chapter_index.extract` into
  human- and subagent-readable Markdown tables and continuity ledgers.

Usage:
  from lib.chapter_index.render import render_book_ledger_md, render_chapter_index_md

Invariants:
  - Escapes pipe (`|`) characters inside table cells so Markdown columns never split.
  - Emits explicit empty-book placeholders when no chapters exist on disk.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from lib.chapter_index.extract import (
    MAX_SUMMARY_CODE_SYMBOLS,
    MAX_SUMMARY_TERMS,
    build_chapter_meta,
    discover_chapters_in_book_order,
    truncate_label,
)
from lib.enums import HeadingLevel
from lib.paths import ROOT_DIR, relativize_path, resolve_root


def format_markdown_cell(items: Sequence[str]) -> str:
    """Format list items concisely for Markdown table cells without pipes breaking columns."""
    if not items:
        return "—"
    return ", ".join(item.replace("|", "\\|") for item in items)


def render_chapter_index_md(root_dir: Path | None = None) -> str:
    """Compile `docs/CHAPTER_INDEX.md` in canonical book order across authored chapters."""
    resolved_root = resolve_root(root_dir, ROOT_DIR)
    chapters = discover_chapters_in_book_order(resolved_root)
    out = [
        "# Apex Textbook Chapter Index",
        "",
        "Compact, auto-generated structural and dependency map (`scripts/build.py`) in book order for reviewers and readers.",
        "",
    ]
    if not chapters:
        out.append("*(No textbook chapters authored yet.)*")
        return "\n".join(out) + "\n"

    for chap_path in chapters:
        rel = relativize_path(chap_path, resolved_root).as_posix()
        cmeta = build_chapter_meta(chap_path)
        out.extend([
            f"## {cmeta.title} (`{rel}`, {cmeta.total_lines} lines)",
            "",
            "| Section | Lines (% Ch.) | Newly Defined Terms & Symbols | First Later Consumers | Visuals |",
            "| :--- | :--- | :--- | :--- | :--- |",
        ])
        for meta in cmeta.sections:
            sec_label = (
                f"**{meta.short_ref}: {meta.label}**"
                if meta.level == HeadingLevel.H2
                else f"↳ `{meta.short_ref}` {meta.label}"
            )
            span = f"`L{meta.start_line}..L{meta.end_line}` ({meta.line_count}, {meta.pct_chapter:.1f}%)"
            toks = [
                *meta.defined_terms[:MAX_SUMMARY_TERMS],
                *(f"`{s}`" for s in meta.code_symbols[:MAX_SUMMARY_CODE_SYMBOLS]),
            ]
            out.append(
                f"| {sec_label} | {span} | {format_markdown_cell(toks)} | "
                f"{format_markdown_cell(meta.consumers)} | {format_markdown_cell(meta.widgets)} |"
            )
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def render_book_ledger_md(root_dir: Path | None = None) -> str:
    """Compile `docs/BOOK_LEDGER.md` listing established terms, math symbols, and code identifiers per chapter."""
    resolved_root = resolve_root(root_dir, ROOT_DIR)
    chapters = discover_chapters_in_book_order(resolved_root)
    out = [
        "# Apex Book Continuity Ledger",
        "",
        "Auto-generated book-ordered inventory (`scripts/build.py`) of established terms, math symbols, and code identifiers across authored chapters.",
        "",
    ]
    if not chapters:
        out.append("*(No textbook chapters authored yet.)*")
        return "\n".join(out) + "\n"

    for chap_path in chapters:
        rel = relativize_path(chap_path, resolved_root).as_posix()
        cmeta = build_chapter_meta(chap_path)
        h2_list = [meta.label for meta in cmeta.sections if meta.level == HeadingLevel.H2]
        out.extend([
            f"## {cmeta.title} (`{rel}`, {cmeta.total_lines} lines, ~{cmeta.prose_words} prose words)",
            "",
            f"- **Sections**: {', '.join(h2_list) if h2_list else '—'}",
            f"- **Defined Terms**: {', '.join(cmeta.all_terms) if cmeta.all_terms else '—'}",
            f"- **Math Symbols**: {', '.join(f'`{s}`' for s in cmeta.all_math_symbols) if cmeta.all_math_symbols else '—'}",
            f"- **Code Symbols**: {', '.join(f'`{s}`' for s in cmeta.all_code_symbols) if cmeta.all_code_symbols else '—'}",
            "",
        ])
    return "\n".join(out).rstrip() + "\n"


__all__ = [
    "format_markdown_cell",
    "render_book_ledger_md",
    "render_chapter_index_md",
    "truncate_label",
]
