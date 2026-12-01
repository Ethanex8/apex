"""Unit tests for `scripts/chapter_index.py`, `scripts/eval_rubrics.py`, and notation/appendix rules.

Purpose:
  Verify chapter indexing, downstream consumer linking, book-ordered continuity ledgers,
  word-boundary `_truncate_label`, balanced/guarded `MATH_SYMBOL_RE`, `eval_rubrics`
  emission/scoring/CLI errors, `notation.md` compilation, and appendix validation.

Usage:
  pytest -v scripts/tests/test_chapter_index_and_eval.py

Invariants:
  - Executes strictly against `tmp_path` fixtures without mutating repository indexes.
  - All test functions stay `<= 55` LOC with single-invariant assertions.
"""

from __future__ import annotations

import json
from pathlib import Path

import build
import build_review_plan
import chapter_index
import eval_rubrics
import pytest

from tests.conftest import write_text


def test_chapter_index_generation_and_consumers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify chapter_index renders compact section budgets, novel symbols, drills, widgets, and consumers."""
    assert "No textbook chapters authored yet" in chapter_index.render_chapter_index_md(tmp_path)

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
        "## 2. Standalone Hardware\n"
        "Uses `helper_alpha` and **First Concept** plus `novel_beta`.\n",
    )
    rendered = chapter_index.render_chapter_index_md(tmp_path)
    assert "**Sec 1: 1. Core Foundations**" in rendered
    assert "| Visuals |" in rendered
    assert "<WidgetAlpha />" in rendered
    assert "`helper_alpha`" in rendered
    assert "`novel_beta`" in rendered
    assert "Sec 2" in rendered
    assert chapter_index._format_cell(["a|b"]) == "a\\|b"

    out_idx = tmp_path / "docs" / "CHAPTER_INDEX.md"
    monkeypatch.setattr(chapter_index, "ROOT_DIR", tmp_path)
    monkeypatch.setattr(chapter_index, "CHAPTER_INDEX_MD_PATH", out_idx)
    assert chapter_index.main() == 0
    assert out_idx.is_file()
    ledger_path = tmp_path / "docs" / "BOOK_LEDGER.md"
    assert ledger_path.is_file()
    ledger_txt = ledger_path.read_text(encoding="utf-8")
    assert "# Apex Book Continuity Ledger" in ledger_txt
    assert "- **Sections**:" in ledger_txt


def test_book_ordered_ledger_and_math_symbol_boundaries(tmp_path: Path) -> None:
    """Verify book-ordered BOOK_LEDGER, MATH_SYMBOL_RE backslash/brace guards, and _truncate_label."""
    write_text(
        tmp_path / "roadmap.yaml",
        "book:\n  parts:\n    - id: p1\n      system: brain\n      chapters:\n"
        "        - id: ch-01\n          slug: 02_first\n          title: First\n          summary: Intro.\n"
        "          review_packs:\n            - digital_hw\n"
        "        - id: ch-02\n          slug: 01_second\n          title: Second\n          summary: Next.\n",
    )
    write_text(tmp_path / "docs" / "STYLE_DECISIONS.md", "# SD\n")
    write_text(tmp_path / ".agents" / "skills" / "technical-writing-author" / "references" / "rubric_pack_digital_hw.md", "# Pack\n")
    write_text(tmp_path / "systems" / "brain" / "chapters" / "02_first.md", "# First\n\n## 1. One\nDefine **Alpha** and `tok_a`.\n")
    ch2 = write_text(tmp_path / "systems" / "brain" / "chapters" / "01_second.md", "# Second\n\n## 1. Two\nUse **Beta**.\n")
    rendered_ledger = chapter_index.render_book_ledger_md(tmp_path)
    assert rendered_ledger.index("02_first.md") < rendered_ledger.index("01_second.md")
    write_text(tmp_path / "docs" / "BOOK_LEDGER.md", rendered_ledger)
    write_text(tmp_path / "docs" / "CHAPTER_INDEX.md", chapter_index.render_chapter_index_md(tmp_path))

    plan = build_review_plan.build_review_plan(ch2, root_dir=tmp_path)
    macro = next(t for t in plan.tasks if t.role == "Global Macro & Dependency Critic")
    assert "Alpha" in macro.prompt
    assert "First" in macro.prompt

    math_tokens = chapter_index.MATH_SYMBOL_RE.findall(
        r"$V_{\text{DD}} + S_{t+1} + c_{i+1} + \Sigma_{33} + \sum_{i=0}^{N-1} a_i + \log_2 n + \gg_{\text{log}}$"
    )
    assert math_tokens == [r"V_{\text{DD}}", "S_{t+1}", "c_{i+1}", r"\Sigma_{33}", "a_i"]
    assert chapter_index._truncate_label("Check Your Understanding", limit=22) == "Check Your…"
    assert chapter_index._truncate_label("Supercalifragilistic", limit=10) == "Supercali…"
    assert chapter_index._truncate_label("Short", limit=0) == ""


def test_eval_rubrics_scoring_and_cli_paths(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify eval_rubrics real corpus smoke check, scoring pass/fail exits, and CLI file guards."""
    assert eval_rubrics.main(["--emit", "--rubric", "diff_guardian"]) == 0
    assert "bad_dg03_boilerplate" in capsys.readouterr().out

    corpus_dir = tmp_path / "corpus"
    write_text(corpus_dir / "bad" / "b1.md", "---\nid: b1\nrubric: cold_reader\nexpect: [CR-06]\n---\nSoftware does X.\n")
    write_text(corpus_dir / "good" / "g1.md", "---\nid: g1\nrubric: cold_reader\nexpect: []\n---\nThe compiler emits X.\n")
    cases = eval_rubrics.load_corpus(corpus_dir)
    assert "b1" in eval_rubrics.emit_prompts(cases)["cold_reader"]

    score_ok = eval_rubrics.score_results(cases, {"b1": [{"rule_id": "CR-06", "severity": "P1"}], "g1": []})
    assert score_ok.caught_bad == 1
    assert score_ok.noisy_good == 0

    monkeypatch.setattr(eval_rubrics, "CORPUS_DIR", corpus_dir)
    assert eval_rubrics.main(["--emit", "--rubric", "cold_reader"]) == 0
    assert "### Passage `b1`" in capsys.readouterr().out
    res_ok = write_text(tmp_path / "ok.json", json.dumps({"b1": [{"rule_id": "CR-06", "severity": "P1"}]}))
    assert eval_rubrics.main(["--score", str(res_ok)]) == 0
    assert "Recall: 1/1" in capsys.readouterr().out
    res_fail = write_text(tmp_path / "fail.json", json.dumps({"b1": [], "g1": [{"rule_id": "CR-01", "severity": "P1"}]}))
    assert eval_rubrics.main(["--score", str(res_fail)]) == 1
    fail_err = capsys.readouterr().err
    assert "expected ['CR-06'], got []" in fail_err
    assert "unexpected P0/P1" in fail_err
    assert eval_rubrics.main(["--score", str(tmp_path / "missing.json")]) == 1
    assert eval_rubrics.main(["--score", str(write_text(tmp_path / "bad.json", "{not-json"))]) == 1
    assert eval_rubrics.main(["--score", str(write_text(tmp_path / "list.json", "[]"))]) == 1


def test_build_notation_appendices_and_stale_rules(tmp_path: Path) -> None:
    """Verify notation rendering, appendix duplicate/system checks, and stale audited_rules warnings."""
    not_yaml = write_text(
        tmp_path / "docs" / "notation.yaml",
        "title: Book Notation\nsymbols:\n  - symbol: '\\land'\n    code_form: '&'\n    meaning: AND\n    introduced_in: ch-01\nprose_terms:\n  - ISA\n",
    )
    assert "| $\\land$ | `&` | AND | `ch-01` |" in build.render_notation_md(not_yaml)
    bad_book = {
        "book": {
            "parts": [],
            "appendices": [
                {"id": "app-1", "system": "ghost", "title": "", "path": ""},
                {"id": "app-1", "system": "brain", "title": "Ref", "path": "ref.md"},
            ],
        }
    }
    app_errs: list[str] = []
    build._validate_book_appendices(bad_book["book"], {"brain": {}}, app_errs)
    assert any("Unknown appendix system" in e for e in app_errs)
    assert any("duplicate appendix id" in e.lower() for e in app_errs)

    write_text(tmp_path / "systems" / "brain" / "chapters" / "01_first.md", "# First\n")
    stale_data = {
        "book": {"parts": [{"system": "brain", "chapters": [{"id": "ch-01", "slug": "01_first", "audited_rules": "00000000"}]}]}
    }
    assert len(build.collect_stale_chapter_warnings(stale_data, tmp_path)) == 1
