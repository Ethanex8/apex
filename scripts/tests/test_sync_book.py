#!/usr/bin/env python3
"""Unit tests for `scripts/sync_book.py` and `check_book.py` transclusion/drift verification.

Purpose:
  Verify every sync rewrite rule, AST/symbol anchor resolution, CommonMark 4-tick
  fences, inline-code/math skips, git prose-impact detection, and unclosed fence/math checks.

Usage:
  uv run --with-requirements requirements-dev.txt pytest -v scripts/tests/test_sync_book.py

Invariants:
  - Runs strictly in `tmp_path` without mutating repository chapters or scripts.
  - Zero cross-module `_private` accesses.
"""

from __future__ import annotations

from pathlib import Path

import check_book
import pytest
import sync_book

from tests.conftest import init_git_repo, write_text


def _make_git_book_repo(tmp_path: Path) -> tuple[Path, Path]:
    """Create an initialized git repo with one Python module and one intentionally drifted chapter."""
    src = write_text(
        tmp_path / "systems" / "demo" / "sim" / "alu.py",
        '"""ALU module."""\n'
        "\n"
        "MASK = 0xFF\n"
        "\n"
        "def add(a: int, b: int) -> int:\n"
        '    """Add two ints."""\n'
        "    return (a + b) & MASK\n",
    )
    chap = write_text(
        tmp_path / "systems" / "demo" / "chapters" / "01_alu.md",
        "# Chapter 1\n\n"
        "## Section One Adder\n\n"
        "See [`add`](../sim/alu.py#L1) in [`alu.py`](../sim/alu.py) (`1` lines).\n\n"
        "<!-- book-sync: add -->\n"
        "<<< @/systems/demo/sim/alu.py#L1\n",
    )
    init_git_repo(tmp_path, commit_message="initial")
    return src, chap


def test_sync_book_rewrites_and_fences(tmp_path: Path) -> None:
    """Verify sync_book rewrites transclusions, links, labels, and badges while ignoring fences."""
    write_text(
        tmp_path / "systems" / "demo" / "sim" / "alu.py",
        "PAD = 0\n"
        "PAD2 = 1\n"
        "def compute(x: int) -> int:\n"
        "    val = x * 2\n"
        "    return val + 1\n",
    )
    chap = write_text(
        tmp_path / "systems" / "demo" / "chapters" / "01.md",
        "# Ch 1\n\n"
        "Call [`compute(x)`](../sim/alu.py#L1), [`compute`](../sim/alu.py), or "
        '[body lines 1–1](../sim/alu.py#L1 "anchor: compute[\'val = x * 2\'..\'return val + 1\']").\n'
        'File [`alu.py`](../sim/alu.py) (`1` lines), [`unknown_sym`](../sim/alu.py), [external](https://example.com#L1), '
        'inline `[body](../sim/alu.py#L1 "anchor: compute")`, [miss](nope.py#L1).\n\n'
        "<!-- book-sync: compute -->\n"
        "<<< @/systems/demo/sim/alu.py#L1\n\n"
        "```md\n"
        "<!-- book-sync: fake -->\n"
        "<<< @/systems/demo/sim/alu.py#L1\n"
        "```\n"
        "$$\n"
        "[`compute`](../sim/alu.py#L1)\n"
        "$$\n",
    )
    original = chap.read_text(encoding="utf-8")
    changed, errors = sync_book.sync_all_chapters(tmp_path, check_only=True)
    assert errors == []
    assert changed == [chap]
    assert chap.read_text(encoding="utf-8") == original

    changed2, errors2 = sync_book.sync_all_chapters(tmp_path, check_only=False)
    assert errors2 == []
    assert changed2 == [chap]
    updated = chap.read_text(encoding="utf-8")
    assert "[`compute(x)`](../sim/alu.py#L3-L5)" in updated
    assert "[`compute`](../sim/alu.py#L3-L5)" in updated
    assert '[body lines 4–5](../sim/alu.py#L4-L5 "anchor: compute[\'val = x * 2\'..\'return val + 1\']")' in updated
    assert "(`5` lines)" in updated
    assert "<<< @/systems/demo/sim/alu.py#L3-L5" in updated
    for untouched in (
        "[`unknown_sym`](../sim/alu.py)",
        "[external](https://example.com#L1)",
        '`[body](../sim/alu.py#L1 "anchor: compute")`',
        "[miss](nope.py#L1)",
        "<!-- book-sync: fake -->\n<<< @/systems/demo/sim/alu.py#L1",
        "$$\n[`compute`](../sim/alu.py#L1)\n$$",
    ):
        assert untouched in updated

    chap.write_text(chap.read_text(encoding="utf-8") + '\n[bad](../sim/alu.py "anchor: no_such_sym")\n', encoding="utf-8")
    _, bad_anchor_errs = sync_book.sync_all_chapters(tmp_path, check_only=True)
    assert len(bad_anchor_errs) == 1
    assert "no_such_sym" in bad_anchor_errs[0]


def test_sync_book_prose_impact_and_cli(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify git diff prose-impact distinguishes line shifts from edits inside transcluded spans."""
    src, chap = _make_git_book_repo(tmp_path)
    src.write_text(
        '"""ALU module."""\n'
        "\n"
        "HEADER_COMMENT = 1\n"
        "MASK = 0xFF\n\n"
        "def add(a: int, b: int) -> int:\n"
        '    """Add two ints."""\n'
        "    return (a + b) & MASK\n",
        encoding="utf-8",
    )
    assert sync_book.detect_prose_impact("HEAD", tmp_path) == []

    src.write_text(
        src.read_text(encoding="utf-8").replace("return (a + b) & MASK", "return (a + b + 0) & MASK"),
        encoding="utf-8",
    )
    impacts = sync_book.detect_prose_impact("HEAD", tmp_path)
    assert len(impacts) == 1
    assert "Section One Adder" in impacts[0]
    assert "(add)" in impacts[0]

    monkeypatch.setattr(sync_book, "ROOT_DIR", tmp_path)
    assert sync_book.main(["--check"]) == 1
    assert sync_book.main([]) == 0
    assert sync_book.main(["--check"]) == 0
    capsys.readouterr()
    assert sync_book.main(["--prose-impact", "HEAD"]) == 0
    captured = capsys.readouterr().out
    assert "Section One Adder" in captured
    assert "(add)" in captured
    with pytest.raises(RuntimeError, match="nonexistent_ref_xyz"):
        sync_book.detect_prose_impact("nonexistent_ref_xyz", tmp_path)

    chap.write_text(chap.read_text(encoding="utf-8").replace("book-sync: add", "book-sync: missing_fn"), encoding="utf-8")
    assert sync_book.main(["--check"]) == 1


def test_check_book_detects_all_violations(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify check_book catches legacy directives, unanchored links, bare lines, tildes, and open math."""
    write_text(tmp_path / "systems" / "demo" / "sim" / "a.py", "def f() -> int:\n    return 1\n")
    chap = write_text(
        tmp_path / "systems" / "demo" / "chapters" / "01.md",
        "<!-- expect-symbol: f -->\n"
        "<!-- book-sync: f -->\n"
        "no transclude here\n"
        "<<< @/systems/demo/sim/a.py#L1-L99\n"
        "<<< @/systems/demo/sim/missing.py#L1\n"
        "<<< @/systems/demo/sim/a.py#L1-L2\n"
        "[bad](../sim/missing.py#L1) [oob](../sim/a.py#L9) [unanchored](../sim/a.py#L1) "
        '[drift](../sim/a.py#L1 "anchor: f")\n'
        "Roughly ~5 ms~ strike, see line 42.\n"
        "$$\nx = 1\n",
    )
    result = check_book.validate_chapters(tmp_path)
    assert result.chapter_count == 1
    joined = "\n".join(result.errors)
    for expected_msg in (
        "Legacy '<!-- expect-symbol:",
        "Unused book-sync directive",
        "Out-of-bounds transclusion",
        "Transcluded file does not exist",
        "Missing '<!-- book-sync:",
        "Broken relative link target",
        "Out-of-bounds line citation",
        "Unanchored #L link",
        "Line link drift",
        "GFM strikethrough",
        "Unanchored prose line number",
        "Unclosed '$$' math block",
    ):
        assert expected_msg in joined

    monkeypatch.setattr(check_book, "ROOT_DIR", tmp_path)
    assert check_book.main() == 1

    chap.write_text(
        "# Clean\n\nSee [`f`](../sim/a.py#L1-L2) in [`a.py`](../sim/a.py) (`2` lines).\n\n"
        "<!-- book-sync: f -->\n"
        "<<< @/systems/demo/sim/a.py#L1-L2\n",
        encoding="utf-8",
    )
    assert check_book.main() == 0


def test_check_book_fences_links_and_drift(tmp_path: Path) -> None:
    """Verify check_book ignores fences/inline code/fragments while flagging drift and bad anchors."""
    write_text(tmp_path / "systems" / "demo" / "sim" / "a.py", "CONST = 1\ndef f() -> int:\n    return 1\n")
    write_text(
        tmp_path / "systems" / "demo" / "chapters" / "01.md",
        "# T\n\n"
        "```python\n<<< @/systems/demo/sim/a.py#L1\n```\n"
        "`[f](a.py#L1)` [ext](https://x.test) [sec](#top) [frag](../sim/a.py#hdr) [`a + b`](../sim/a.py#L1)\n"
        '[miss](../sim/a.py#L1 "anchor: nope")\n'
        "<!-- book-sync: f -->\n<<< @/systems/demo/sim/a.py#L1\n"
        "<!-- book-sync: missing_sym -->\n<<< @/systems/demo/sim/a.py#L1\n",
    )
    errs = check_book.validate_chapters(tmp_path).errors
    joined = "\n".join(errs)
    assert len(errs) == 4
    assert "Unanchored #L link '../sim/a.py#L1'" in joined
    assert "Transclusion drift for 'f'" in joined
    assert "Symbol 'missing_sym' not found" in joined
    assert "Symbol 'nope' not found" in joined


def test_sync_book_labels_and_clean_prose_impact(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify single-line label rewrites, missing-anchor errors, and prose-impact missing-anchor skips."""
    write_text(tmp_path / "systems" / "demo" / "sim" / "a.py", "CONST = 1\ndef f() -> int:\n    return 1\n")
    chap = write_text(
        tmp_path / "systems" / "demo" / "chapters" / "01.md",
        '## Sec\n\nSee [line 99](../sim/a.py#L99 "anchor: CONST") and [`a + b`](../sim/a.py#L1) [#sec](#sec).\n\n'
        "<!-- book-sync: missing_sym -->\n<<< @/systems/demo/sim/a.py#L1\n",
    )
    updated, sync_errs = sync_book.sync_chapter_text(chap, tmp_path)
    assert '[line 1](../sim/a.py#L1 "anchor: CONST")' in updated
    assert "[`a + b`](../sim/a.py#L1) [#sec](#sec)" in updated
    assert len(sync_errs) == 1
    assert "missing_sym" in sync_errs[0]

    src2, chap2 = _make_git_book_repo(tmp_path / "repo2")
    monkeypatch.setattr(sync_book, "ROOT_DIR", tmp_path / "repo2")
    assert sync_book.main(["--prose-impact", "HEAD"]) == 0
    src2.write_text("MASK = 1\n", encoding="utf-8")
    chap2.write_text(chap2.read_text(encoding="utf-8").replace("book-sync: add", "book-sync: nope"), encoding="utf-8")
    assert sync_book.detect_prose_impact("HEAD", tmp_path / "repo2") == []


def test_sync_book_binary_escapes_and_4tick_fences(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Cover binary links, path escapes, 4-backtick fences, missing transclusions, and bad git refs."""
    repo = tmp_path / "repo"
    (repo / "systems" / "demo" / "sim").mkdir(parents=True, exist_ok=True)
    (repo / "systems" / "demo" / "sim" / "blob.bin").write_bytes(b"\x80\xff\x00\xfe")
    write_text(repo / "systems" / "demo" / "sim" / "alu.py", "PAD = 0\ndef f() -> int:\n    return 1\n")
    write_text(tmp_path / "outside.py", "X = 1\n")
    chap = write_text(
        repo / "systems" / "demo" / "chapters" / "01.md",
        "# H\n\n"
        "[bin](../sim/blob.bin) [esc](../../../../outside.py#L1) "
        "\\` [`f`](../sim/alu.py#L1) `` `[skip](../../../../outside.py#L1)` ``\n"
        "````md\n```python\n<!-- book-sync: f -->\n<<< @/systems/demo/sim/missing.py#L99\n```\nnot_closing ``` still_in_fence\n````\n"
        "<!-- book-sync: f -->\n<<< @/systems/demo/sim/missing.py#L1\n"
        "<!-- book-sync: f -->\n<<< @/../../outside.py#L1\n",
    )
    synced, errs = sync_book.sync_chapter_text(chap, repo)
    assert len(errs) == 3
    joined = "\n".join(errs)
    assert "Path escapes repository root" in joined
    assert "Transcluded file does not exist" in joined
    assert "Transclusion escapes repository root" in joined
    assert "[bin](../sim/blob.bin)" in synced
    assert "\\` [`f`](../sim/alu.py#L2-L3) `` `[skip](../../../../outside.py#L1)` ``" in synced
    assert "```python\n<!-- book-sync: f -->\n<<< @/systems/demo/sim/missing.py#L99" in synced

    _make_git_book_repo(tmp_path / "g")
    monkeypatch.setattr(sync_book, "ROOT_DIR", tmp_path / "g")
    assert sync_book.main(["--prose-impact", "nonexistent_ref_999"]) == 1


def test_check_book_unclosed_fences_and_escapes(tmp_path: Path) -> None:
    """Cover check_book unclosed fences, escaped currency '$', inline-code tildes, strikethrough, and repo escapes."""
    write_text(
        tmp_path / "systems" / "demo" / "chapters" / "01.md",
        "# H\n\nCost \\$10 and ~5 ms~ (`~tilde~`). [esc](../../../../outside.py#L1)\n"
        "<<< @/../../outside.py#L1\n"
        "````md\n<!-- still open fence\n",
    )
    errs = check_book.validate_chapters(tmp_path).errors
    joined = "\n".join(errs)
    assert len(errs) == 4
    assert "Unclosed fenced code block" in joined
    assert joined.count("GFM strikethrough") == 1
    assert joined.count("escapes repository root") == 2
