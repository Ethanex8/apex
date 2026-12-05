"""Unit tests for `scripts/eval_rubrics.py` rubric regression evaluation tooling.

Purpose:
  Verify real corpus emission, isolated passage frontmatter/rubric validation errors,
  recall and false-positive precision scoring, malformed rule-ID warnings, and CLI flags.

Usage:
  uv run --with-requirements requirements-dev.txt pytest -v scripts/tests/test_eval_rubrics.py

Invariants:
  - Runs against `tmp_path` fixtures plus a smoke check against `docs/calibration/corpus/`.
  - Covers every corpus parsing error and CLI error path.
"""

from __future__ import annotations

import json
from pathlib import Path

import eval_rubrics
import pytest
from lib.enums import RubricKey

from tests.conftest import write_text


def test_eval_rubrics_scoring_and_cli_paths(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify eval_rubrics real corpus smoke check, scoring pass/fail exits, and CLI file guards."""
    assert eval_rubrics.main(["--emit", "--rubric", RubricKey.DIFF_GUARDIAN]) == 0
    assert "bad_dg03_boilerplate" in capsys.readouterr().out

    corpus_dir = tmp_path / "corpus"
    write_text(
        corpus_dir / "bad" / "b1.md",
        "---\nid: b1\nrubric: companion_editor\nexpect: [CE-07]\n---\nSoftware does X.\n",
    )
    write_text(
        corpus_dir / "good" / "g1.md",
        "---\nid: g1\nrubric: companion_editor\nexpect: []\n---\nThe compiler emits X.\n",
    )
    cases = eval_rubrics.load_corpus(corpus_dir)
    assert "b1" in eval_rubrics.emit_prompts(cases)["companion_editor"]

    score_ok = eval_rubrics.score_results(
        cases, {"b1": [{"rule_id": "CE-07", "severity": "P1"}], "g1": []}
    )
    assert score_ok.caught_bad == 1
    assert score_ok.noisy_good == 0

    assert eval_rubrics.main(["--emit", "--rubric", "companion_editor"], corpus_dir=corpus_dir) == 0
    assert "### Passage `b1`" in capsys.readouterr().out

    res_warn = write_text(
        tmp_path / "warn.json",
        json.dumps({"b1": [{"rule_id": "BAD_ID", "severity": "P1"}, {"rule_id": "CE-07", "severity": "P1"}]}),
    )
    assert eval_rubrics.main(["--score", str(res_warn)], corpus_dir=corpus_dir) == 0
    assert "WARNING: Non-standard rule_id 'BAD_ID'" in capsys.readouterr().err

    res_fail = write_text(
        tmp_path / "fail.json",
        json.dumps({"b1": [], "g1": [{"rule_id": "CE-01", "severity": "P1"}]}),
    )
    assert eval_rubrics.main(["--score", str(res_fail)], corpus_dir=corpus_dir) == 1
    fail_err = capsys.readouterr().err
    assert "expected ['CE-07'], got []" in fail_err
    assert "unexpected P0/P1" in fail_err

    assert eval_rubrics.main(["--score", str(tmp_path / "missing.json")], corpus_dir=corpus_dir) == 1
    assert eval_rubrics.main(["--score", str(write_text(tmp_path / "bad.json", "{not-json"))], corpus_dir=corpus_dir) == 1
    assert eval_rubrics.main(["--score", str(write_text(tmp_path / "list.json", "[]"))], corpus_dir=corpus_dir) == 1
    with pytest.raises(SystemExit):
        eval_rubrics.main([], corpus_dir=corpus_dir)


def test_eval_rubrics_corpus_frontmatter_and_rubric_errors(tmp_path: Path) -> None:
    """Verify load_corpus rejects missing rubrics, unknown rubrics, and broken frontmatter."""
    assert eval_rubrics.load_corpus(tmp_path / "empty_corpus") == []

    no_rub = tmp_path / "no_rub"
    write_text(no_rub / "bad" / "c1.md", "---\nid: c1\nexpect: []\n---\nText.\n")
    with pytest.raises(ValueError, match="must declare 'rubric'"):
        eval_rubrics.load_corpus(no_rub)

    bad_rub = tmp_path / "bad_rub"
    write_text(bad_rub / "good" / "c2.md", "---\nid: c2\nrubric: ghost_rubric\n---\nText.\n")
    with pytest.raises(ValueError, match="Unknown rubric 'ghost_rubric'"):
        eval_rubrics.load_corpus(bad_rub)
