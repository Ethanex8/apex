"""Unit tests for `scripts/chapter_index.py` and `scripts/lib/chapter_index/`.

Purpose:
  Verify chapter indexing, downstream consumer linking, book-ordered continuity ledgers,
  word-boundary `truncate_label`, pipe-safe `format_markdown_cell`, and `MATH_SYMBOL_RE`.

Usage:
  uv run --with-requirements requirements-dev.txt pytest -v scripts/tests/test_chapter_index.py

Invariants:
  - Executes strictly against `tmp_path` fixtures without mutating repository indexes.
  - Zero cross-module `_private` accesses.
"""

from __future__ import annotations

from pathlib import Path

import build_review_plan
import chapter_index
from lib.chapter_index import (
    format_markdown_cell,
    render_book_ledger_md,
    render_chapter_index_md,
    truncate_label,
)
from lib.markdown import MATH_SYMBOL_RE

from tests.conftest import write_text


def test_chapter_index_generation_and_consumers(tmp_path: Path) -> None:
    """Verify chapter_index renders compact section budgets, novel symbols, widgets, and consumers."""
    assert "No textbook chapters authored yet" in render_chapter_index_md(tmp_path)
    assert "No textbook chapters authored yet" in render_book_ledger_md(tmp_path)

    write_text(
        tmp_path / "systems" / "demo" / "chapters" / "01_demo.md",
        "# Demo Systems Chapter\n\n"
        "## 1. Core Foundations\n"
        "### First Mechanics\n"
        "```python\n## fake\n```\n"
        "Introduce **First Concept** and [`helper_alpha`](../sim/mod.py#L1-L4).\n"
        "<WidgetAlpha />\n"
        "### Second Layer\n"
        "Pure prose sentence with `val` only.\n"
        "```mermaid\nflowchart TD\n    A --> B\n```\n"
        "## 2. Standalone Hardware\n"
        "Uses `helper_alpha` and **First Concept** plus `novel_beta`.\n",
    )
    rendered = render_chapter_index_md(tmp_path)
    assert "**Sec 1: 1. Core Foundations**" in rendered
    assert "| Visuals |" in rendered
    assert "<WidgetAlpha />" in rendered
    assert "mermaid:L" in rendered
    assert "`helper_alpha`" in rendered
    assert "`novel_beta`" in rendered
    assert "Sec 2" in rendered
    assert format_markdown_cell(["a|b"]) == "a\\|b"

    out_idx = tmp_path / "docs" / "CHAPTER_INDEX.md"
    out_ledger = tmp_path / "docs" / "BOOK_LEDGER.md"
    assert chapter_index.main(root_dir=tmp_path, index_path=out_idx, ledger_path=out_ledger) == 0
    assert out_idx.is_file()
    assert out_ledger.is_file()
    ledger_txt = out_ledger.read_text(encoding="utf-8")
    assert "# Apex Book Continuity Ledger" in ledger_txt
    assert "- **Sections**:" in ledger_txt


def test_book_ordered_ledger_and_math_symbol_boundaries(tmp_path: Path) -> None:
    """Verify book-ordered BOOK_LEDGER, MATH_SYMBOL_RE backslash/brace guards, and truncate_label."""
    write_text(
        tmp_path / "roadmap.yaml",
        "book:\n  parts:\n    - id: p1\n      system: brain\n      chapters:\n"
        "        - id: ch-01\n          slug: 02_first\n          title: First\n          summary: Intro.\n"
        "          review_packs:\n            - digital_hw\n"
        "        - id: ch-02\n          slug: 01_second\n          title: Second\n          summary: Next.\n",
    )
    write_text(tmp_path / "docs" / "STYLE_DECISIONS.md", "# SD\n")
    write_text(
        tmp_path / ".agents" / "skills" / "technical-writing-author" / "references" / "rubric_pack_digital_hw.md",
        "# Pack\n",
    )
    write_text(
        tmp_path / "systems" / "brain" / "chapters" / "02_first.md",
        "# First\n\n## 1. One\nDefine **Alpha** and `tok_a`.\n",
    )
    ch2 = write_text(
        tmp_path / "systems" / "brain" / "chapters" / "01_second.md",
        "# Second\n\n## 1. Two\nUse **Beta**.\n",
    )
    rendered_ledger = render_book_ledger_md(tmp_path)
    assert rendered_ledger.index("02_first.md") < rendered_ledger.index("01_second.md")
    write_text(tmp_path / "docs" / "BOOK_LEDGER.md", rendered_ledger)
    write_text(tmp_path / "docs" / "CHAPTER_INDEX.md", render_chapter_index_md(tmp_path))

    plan = build_review_plan.build_review_plan(ch2, root_dir=tmp_path)
    editor = next(t for t in plan.tasks if t.role.startswith("Companion Editor"))
    assert "Alpha" in editor.prompt
    assert "First" in editor.prompt

    math_tokens = MATH_SYMBOL_RE.findall(
        r"$V_{\text{DD}} + S_{t+1} + c_{i+1} + \Sigma_{33} + \sum_{i=0}^{N-1} a_i + \log_2 n + \gg_{\text{log}}$"
    )
    assert math_tokens == [r"V_{\text{DD}}", "S_{t+1}", "c_{i+1}", r"\Sigma_{33}", "a_i"]
    assert truncate_label("Check Your Understanding", limit=22) == "Check Your…"
    assert truncate_label("Supercalifragilistic", limit=10) == "Supercali…"
    assert truncate_label("Exact") == "Exact"
    assert truncate_label("Short", limit=0) == ""
