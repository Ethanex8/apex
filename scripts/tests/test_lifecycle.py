#!/usr/bin/env python3
"""Unit tests for `scripts/build.py` and `scripts/step.py` roadmap/lifecycle tooling.

Purpose:
  Verify DAG/schema/step validation, metric computation, dynamic Markdown compilation,
  `--check` drift detection, safe YAML parsing, `step.py` CLI transitions (`status`,
  `next`, `review`, `approve`, `reset`), and atomic rollback on failure.

Usage:
  uv run --with-requirements requirements-dev.txt pytest -v \\
    --cov=build --cov=step --cov-fail-under=95 scripts/tests/test_lifecycle.py

Invariants:
  - Executes exclusively against `tmp_path` fixtures without touching repository `roadmap.yaml`.
  - Maintains >=95% line coverage across both `scripts/build.py` and `scripts/step.py`.
"""

from __future__ import annotations

import copy
from pathlib import Path

import build
import check_book
import pytest
import step
import sync_book
import yaml

from tests.conftest import write_text


def _sample_book() -> dict:
    """Return a valid two-part, two-chapter book manifest covering `alpha-01` and `beta-01`."""
    return {
        "title": "Demo Apex Textbook",
        "subtitle": "From logic gates to locomotion",
        "parts": [
            {
                "id": "part-1",
                "number": "I",
                "system": "alpha",
                "title": "Alpha Foundations",
                "summary": "Core digital concepts",
                "chapters": [
                    {
                        "id": "ch-01",
                        "number": 1,
                        "slug": "01_alpha_core",
                        "title": "Alpha Core",
                        "summary": "Foundations",
                        "steps": ["alpha-01"],
                    }
                ],
            },
            {
                "id": "part-2",
                "number": "II",
                "system": "beta",
                "title": "Beta Actuation",
                "summary": "Drive hardware",
                "chapters": [
                    {
                        "id": "ch-02",
                        "number": 2,
                        "slug": "02_beta_drive",
                        "title": "Beta Drive",
                        "summary": "Torque stage",
                        "steps": ["beta-01"],
                    }
                ],
            },
        ],
    }


def _sample_step(
    step_id: str,
    system: str,
    mode: str,
    title: str,
    deliverables: list[str],
    verification: str,
) -> dict[str, object]:
    """Return a valid pending step dict for synthetic roadmap tests."""
    return {
        "id": step_id,
        "system": system,
        "phase": f"{system}-p1",
        "mode": mode,
        "status": "pending",
        "title": title,
        "first_principles": "Mechanism",
        "reference_reading": "Ch 1",
        "deliverables": deliverables,
        "verification": verification,
    }


def _sample_roadmap() -> dict:
    """Build a valid minimal two-system (`alpha` -> `beta`) roadmap dictionary for testing."""
    return {
        "repository": {
            "title": "Demo Apex",
            "tagline": "Test tagline",
            "robot_class": "2.5 kg quadruped",
            "estimated_total_bom_usd": "\\$500",
        },
        "safety_guardrails": [{"name": "SELV", "description": "Under 22V"}],
        "phased_procurement": [{"stage": "Phase A", "est_cost_usd": "\\$100", "items": "Dev board"}],
        "systems": [
            {
                "id": "alpha", "order": 1, "name": "Alpha Core", "role": "Compute",
                "workspace": "systems/alpha", "est_weeks": "2w",
                "graduation_demo": "Runs sim", "depends_on": [],
                "phases": [{"id": "alpha-p1", "name": "Phase 1"}],
            },
            {
                "id": "beta", "order": 2, "name": "Beta Drive", "role": "Actuator",
                "workspace": "systems/beta", "est_weeks": "2w",
                "graduation_demo": "Spins motor", "depends_on": ["alpha"],
                "phases": [{"id": "beta-p1", "name": "Phase 1"}],
            },
        ],
        "book": _sample_book(),
        "steps": [
            _sample_step("alpha-01", "alpha", "couch", "Step Alpha 1", ["systems/alpha/a.py"], "python3 -m pytest systems/alpha"),
            _sample_step("beta-01", "beta", "bench", "Step Beta 1", ["bench"], "Spin motor cleanly"),
        ],
    }


def _patch_tmp_repo(tmp_path: Path, mp: pytest.MonkeyPatch, data: dict) -> Path:
    """Point `build` and `step` module globals to `tmp_path` and write `roadmap.yaml`."""
    yaml_path = tmp_path / "roadmap.yaml"
    yaml_path.write_text(yaml.dump(data, sort_keys=False), encoding="utf-8")
    mp.setattr(build, "ROOT_DIR", tmp_path)
    mp.setattr(build, "ROADMAP_YAML_PATH", yaml_path)
    mp.setattr(build, "ROADMAP_MD_PATH", tmp_path / "ROADMAP.md")
    mp.setattr(build, "README_MD_PATH", tmp_path / "README.md")
    mp.setattr(build, "CHAPTER_INDEX_MD_PATH", tmp_path / "docs" / "CHAPTER_INDEX.md")
    mp.setattr(step, "ROOT_DIR", tmp_path)
    mp.setattr(step, "ROADMAP_YAML_PATH", yaml_path)
    return yaml_path


def test_validate_roadmap_dag_and_yaml_loader(tmp_path: Path) -> None:
    """Verify valid roadmaps pass, DAG cycles/self/unknown deps fail, and `load_roadmap` guards bad YAML."""
    data = _sample_roadmap()
    assert build.validate_roadmap(data) == []

    cyc = copy.deepcopy(data)
    cyc["systems"][0]["depends_on"] = ["beta"]
    assert "Cycle detected" in "\n".join(build.validate_roadmap(cyc))

    self_dep = copy.deepcopy(data)
    self_dep["systems"][0]["depends_on"] = ["alpha"]
    assert "Self-dependency" in "\n".join(build.validate_roadmap(self_dep))

    unk_dep = copy.deepcopy(data)
    unk_dep["systems"][0]["depends_on"] = ["ghost"]
    assert "Unknown dependency 'ghost'" in "\n".join(build.validate_roadmap(unk_dep))

    with pytest.raises(ValueError, match="not found"):
        build.load_roadmap(tmp_path / "missing.yaml")
    bad_yaml = tmp_path / "bad.yaml"
    bad_yaml.write_text("systems: [unclosed\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Failed to parse"):
        build.load_roadmap(bad_yaml)
    scalar_yaml = tmp_path / "scalar.yaml"
    scalar_yaml.write_text("- just\n- a\n- list\n", encoding="utf-8")
    with pytest.raises(ValueError, match="must be a YAML mapping"):
        build.load_roadmap(scalar_yaml)


def test_validate_roadmap_system_and_phase_errors() -> None:
    """Verify validate_roadmap reports invalid system IDs, duplicate systems, and bad phases."""
    d = _sample_roadmap()
    d["systems"][0].update({"id": "BAD_ID", "order": 9, "name": "", "phases": "not_list"})
    d["systems"].append(
        {
            "id": "beta",
            "order": 2,
            "name": "Dup",
            "role": "r",
            "workspace": "w",
            "est_weeks": "1w",
            "graduation_demo": "d",
            "phases": [{}, {"id": "beta-p1", "name": ""}, {"id": "wrong-p2", "name": "ok"}],
        }
    )
    d["systems"].append("not_a_dict")
    joined = "\n".join(build.validate_roadmap(d))
    assert "Invalid system id" in joined
    assert "Duplicate system id 'beta'" in joined
    assert "Phase missing 'id'" in joined
    assert "Duplicate phase id 'beta-p1'" in joined
    assert "must start with 'beta-'" in joined

    empty_errs = "\n".join(build.validate_roadmap({"systems": "bad", "steps": "bad"}))
    assert "'systems' must be a list" in empty_errs
    assert "'steps' must be a list" in empty_errs


def test_validate_roadmap_step_and_type_errors() -> None:
    """Verify step numbering, mode/status, approved_date formatting, and couch verification checks."""
    d = _sample_roadmap()
    d["steps"].extend(
        [
            "bad_step_type",
            {"title": "no id"},
            copy.deepcopy(d["steps"][0]),
            {
                "id": "alpha-03", "system": "missing_sys", "phase": "beta-p1",
                "mode": "invalid_mode", "status": "approved", "title": "",
                "first_principles": "fp", "reference_reading": "rr",
                "deliverables": [], "verification": "",
            },
            {
                "id": "badformat", "system": "beta", "phase": "missing_phase",
                "mode": "couch", "status": "bad_status", "title": "t",
                "first_principles": "fp", "reference_reading": "rr",
                "deliverables": ["x"], "verification": "uv run pytest (prose note)",
            },
            {
                "id": "beta-02", "system": "beta", "phase": "alpha-p1",
                "mode": "couch", "status": "approved", "approved_date": "not-a-date",
                "title": "t", "first_principles": "fp", "reference_reading": "rr",
                "deliverables": ["x"], "verification": "pytest_bare_bad",
            },
        ]
    )
    joined = "\n".join(build.validate_roadmap(d))
    for expected in (
        "Duplicate step id 'alpha-01'",
        "missing required 'approved_date'",
        "Invalid approved_date 'not-a-date'",
        "Step numbers must be sequential",
        "Couch step 'verification' must start with",
        "expected one of ['bench', 'couch']",
        "expected one of ['approved', 'in_review', 'pending']",
    ):
        assert expected in joined


def test_metrics_badges_and_dynamic_markdown_rendering() -> None:
    """Verify progress bars, badge errors, active/completed queues, and dynamic step counts."""
    assert build.render_progress_bar(50.0, width=10) == "█████░░░░░"
    assert build.status_badge("in_review") == "🔍 In Review"
    with pytest.raises(ValueError, match=r"Invalid step status.*'approved', 'in_review', 'pending'"):
        build.status_badge("unknown")
    assert build.mode_badge("couch") == "🛋️ Couch"
    with pytest.raises(ValueError, match=r"Invalid step mode.*'bench', 'couch'"):
        build.mode_badge("teleport")

    data = _sample_roadmap()
    data["steps"][0].update(
        {"status": "approved", "approved_date": "2026-11-15", "pr_url": "https://pr/1"}
    )
    data["steps"][1]["status"] = "approved"
    data["steps"][1]["approved_date"] = "2026-11-16"
    metrics = build.compute_metrics(data)
    assert metrics["total_approved"] == 2
    assert metrics["active_step"] is None

    readme = build.render_readme_md(data, metrics)
    roadmap_md = build.render_roadmap_md(data, metrics)
    assert "All 2 steps completed!" in readme
    assert "all 2 step checklists" in readme
    assert "2-part, 2-chapter" in readme
    assert "186" not in readme
    assert "[PR](https://pr/1)" in roadmap_md
    assert "[`alpha`](#1-alpha--alpha-core)" in roadmap_md


def test_build_main_modes_and_invariant_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify build.main() rejects invalid roadmaps before syncing and handles check/write drift."""
    data = _sample_roadmap()
    with monkeypatch.context() as mp:
        yaml_path = _patch_tmp_repo(tmp_path, mp, data)
        # Invalid roadmap fails BEFORE touching sync_book
        sync_called = False

        def spy_sync(*_a: object, **_kw: object) -> tuple[list[Path], list[str]]:
            """Record invocation when verifying sync_all_chapters is skipped."""
            nonlocal sync_called
            sync_called = True
            return [], []

        mp.setattr(sync_book, "sync_all_chapters", spy_sync)
        bad = copy.deepcopy(data)
        bad["systems"][0]["depends_on"] = ["alpha"]
        yaml_path.write_text(yaml.dump(bad, sort_keys=False), encoding="utf-8")
        assert build.main([]) == 1
        assert not sync_called

    with monkeypatch.context() as mp:
        yaml_path = _patch_tmp_repo(tmp_path, mp, data)
        assert build.main(["--check"]) == 1  # Missing ROADMAP.md / README.md
        assert build.main([]) == 0
        assert build.main(["--check"]) == 0

        mp.setattr(sync_book, "sync_all_chapters", lambda *_a, **_kw: ([], ["sync boom"]))
        assert build.main([]) == 1
        mp.setattr(sync_book, "sync_all_chapters", lambda *_a, **_kw: ([], []))
        mp.setattr(check_book, "validate_chapters", lambda *_a, **_kw: (["book boom"], 0, 0))
        assert build.main([]) == 1

        yaml_path.unlink()
        assert build.main(["--check"]) == 1


def test_validate_book_outline_top_and_part_errors() -> None:
    """Verify Roman numerals, top-level book validation, and part schema error reporting."""
    assert [build.int_to_roman(n) for n in (1, 4, 5, 9, 10)] == ["I", "IV", "V", "IX", "X"]

    no_book = _sample_roadmap()
    no_book["book"] = "bad"
    assert "Missing or invalid top-level 'book'" in "\n".join(build.validate_roadmap(no_book))

    bad_parts = _sample_roadmap()
    bad_parts["book"] = {"parts": []}
    joined = "\n".join(build.validate_roadmap(bad_parts))
    assert "[book] Missing 'title'" in joined
    assert "[book] 'parts' must be a non-empty list" in joined

    d = _sample_roadmap()
    d["book"]["parts"] = [
        "bad_part",
        {"id": "", "number": "IX", "system": "ghost", "chapters": []},
        {"id": "part-x", "number": "III", "system": "alpha", "title": "Ok", "summary": "Ok", "chapters": []},
        {"id": "part-x", "number": "IV", "system": "beta", "title": "Dup", "summary": "Dup", "chapters": []},
    ]
    errs = "\n".join(build.validate_roadmap(d))
    assert "Part entry #1 must be a mapping" in errs
    assert "Missing or duplicate part id" in errs
    assert "Unknown part system 'ghost'" in errs
    assert "Part 'chapters' must be a non-empty list" in errs
    assert "Missing or duplicate part id 'part-x'" in errs


def test_validate_book_outline_chapter_and_mapping_errors() -> None:
    """Verify chapter slug/title conciseness, duplicate chapter IDs, and step-partitioning errors."""
    d = _sample_roadmap()
    d["book"]["parts"] = [
        {
            "id": "part-1", "number": "I", "system": "alpha", "title": "A", "summary": "A",
            "chapters": ["bad_chap", {"id": "", "number": 9, "slug": "bad", "steps": []}],
        },
        {
            "id": "part-2", "number": "II", "system": "beta", "title": "B", "summary": "B",
            "chapters": [
                {"id": "ch-dup", "number": 3, "slug": "03_beta_drive", "title": "T", "summary": "S", "steps": ["alpha-01", "ghost-01"]},
                {
                    "id": "ch-dup", "number": 4, "slug": "04_beta_extra",
                    "title": "Instruction Set Architecture & Fixed-Width Binary Arithmetic",
                    "summary": "S2", "steps": ["alpha-01"],
                },
            ],
        },
    ]
    errs = "\n".join(build.validate_roadmap(d))
    for msg in (
        "Chapter entry #1 must be a mapping",
        "Chapter slug 'bad' must start with '02_'",
        "Chapter 'steps' must be a non-empty list",
        "Missing or duplicate chapter id 'ch-dup'",
        "Chapter title 'Instruction Set Architecture & Fixed-Width Binary Arithmetic' must be concise",
        "references unknown step 'ghost-01'",
        "belongs to 'alpha', not 'beta'",
        "assigned to multiple chapters",
        "Unmapped steps missing from book chapters",
    ):
        assert msg in errs


def test_validate_book_disk_consistency_and_lookup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify disk chapter registration checks and `step.find_book_chapter` behavior."""
    d = _sample_roadmap()
    chap_dir = tmp_path / "systems" / "alpha" / "chapters"
    chap_dir.mkdir(parents=True)
    registered = chap_dir / "01_alpha_core.md"
    registered.write_text("# Chapter 1\n", encoding="utf-8")
    assert build.validate_roadmap(d, tmp_path) == []

    orphan = chap_dir / "99_orphan.md"
    orphan.write_text("# Orphan\n", encoding="utf-8")
    disk_errs = "\n".join(build.validate_roadmap(d, tmp_path))
    assert "is not registered in book.parts" in disk_errs
    monkeypatch.chdir(tmp_path)
    assert "99_orphan.md" in "\n".join(build.validate_roadmap(d, Path(".")))

    found = step.find_book_chapter(d, "ALPHA-01")
    assert found is not None
    assert found.part["number"] == "I"
    assert found.chapter["number"] == 1
    assert found.step_index == 1
    assert step.find_book_chapter(d, "missing-99") is None


def test_step_cli_status_next_review_and_approve(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify step.py status, next, review, and approve CLI transitions plus flag validation."""
    data = _sample_roadmap()
    with monkeypatch.context() as mp:
        _patch_tmp_repo(tmp_path, mp, data)
        assert step.main(["status"]) == 0
        assert step.main(["status", "alpha"]) == 0
        assert step.main(["status", "unknown_sys"]) == 1
        assert step.main(["next"]) == 0
        next_out = capsys.readouterr().out
        assert "Book Chapter    : Part I · Ch. 1 — Alpha Core" in next_out
        assert "(systems/alpha/chapters/01_alpha_core.md · step 1/1)" in next_out
        assert step.main(["next", "beta"]) == 0
        assert step.main(["next", "unknown_sys"]) == 1

        assert step.main(["review", "alpha-01", "--pr", "   "]) == 1
        assert step.main(["review", "unknown-99"]) == 1
        assert step.main(["review", "alpha-01", "--pr", "https://example.com/pr/9"]) == 0
        loaded = step.load_roadmap()
        assert loaded["steps"][0]["status"] == "in_review"
        assert loaded["steps"][0]["pr_url"] == "https://example.com/pr/9"

        for bad_args in (
            ["approve", "unknown-99"],
            ["approve", "alpha-01", "--date", "  "],
            ["approve", "alpha-01", "--date", "2026/11/15"],
            ["approve", "alpha-01", "--commit", " "],
            ["approve", "alpha-01", "--pr", " "],
        ):
            assert step.main(bad_args) == 1
        assert step.main(["approve", "alpha-01", "--date", "2026-11-15", "--commit", "abc1234", "--pr", "https://example.com/pr/11"]) == 0
        assert step.load_roadmap()["steps"][0]["pr_url"] == "https://example.com/pr/11"


def test_step_cli_reset_completion_and_atomic_rollback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify step.py review-reset, all-approved summary, and atomic rollback on build failure."""
    data = _sample_roadmap()
    with monkeypatch.context() as mp:
        yaml_path = _patch_tmp_repo(tmp_path, mp, data)
        assert step.main(["approve", "alpha-01", "--date", "2026-11-15", "--commit", "abc1234"]) == 0
        assert step.main(["review", "alpha-01"]) == 0
        assert step.load_roadmap()["steps"][0]["approved_date"] is None
        assert step.load_roadmap()["steps"][0]["commit"] is None

        assert step.main(["approve", "alpha-01", "--date", "2026-11-15"]) == 0
        assert step.main(["approve", "beta-01", "--date", "2026-11-15"]) == 0
        capsys.readouterr()
        assert step.main(["next"]) == 0
        assert "All matching steps are approved!" in capsys.readouterr().out
        assert step.main(["reset", "unknown-99"]) == 1
        assert step.main(["reset", "alpha-01"]) == 0

        before = yaml_path.read_text(encoding="utf-8")
        bad_save = copy.deepcopy(data)
        bad_save["steps"][0]["mode"] = "bad_mode"
        assert step.save_and_rebuild(bad_save) == 1
        assert yaml_path.read_text(encoding="utf-8") == before

        mp.setattr(build, "main", lambda _argv=None: 1)
        mutated = copy.deepcopy(data)
        mutated["steps"][0]["title"] = "Should roll back"
        assert step.save_and_rebuild(mutated) == 1
        assert yaml_path.read_text(encoding="utf-8") == before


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
    build.validate_book_appendices(bad_book["book"], {"brain": {}}, app_errs)
    assert any("Unknown appendix system" in e for e in app_errs)
    assert any("duplicate appendix id" in e.lower() for e in app_errs)

    write_text(tmp_path / "systems" / "brain" / "chapters" / "01_first.md", "# First\n")
    stale_data = {
        "book": {"parts": [{"system": "brain", "chapters": [{"id": "ch-01", "slug": "01_first", "audited_rules": "00000000"}]}]}
    }
    assert len(build.collect_stale_chapter_warnings(stale_data, tmp_path)) == 1


def test_foundation_chapter_validation(tmp_path: Path) -> None:
    """Verify `foundation: true` allows `steps: []`, non-boolean fails, and stale Upcoming footers fail."""
    data = _sample_roadmap()
    data["book"]["parts"][0]["chapters"] = [
        {
            "id": "ch-01",
            "number": 1,
            "slug": "01_silicon",
            "title": "Digital Silicon",
            "summary": "Foundations",
            "foundation": True,
            "steps": [],
        },
        {
            "id": "ch-02",
            "number": 2,
            "slug": "02_alpha_core",
            "title": "Alpha Core",
            "summary": "Core ISA",
            "steps": ["alpha-01"],
        },
    ]
    data["book"]["parts"][1]["chapters"][0].update({"number": 3, "slug": "03_beta_drive", "id": "ch-03"})
    write_text(tmp_path / "systems" / "alpha" / "chapters" / "01_silicon.md", "# Chapter 1 Digital Silicon\n")
    assert build.validate_roadmap(data, tmp_path) == []

    bad_bool = copy.deepcopy(data)
    bad_bool["book"]["parts"][0]["chapters"][0]["foundation"] = "yes"
    assert any("'foundation' must be a boolean" in e for e in build.validate_roadmap(bad_bool, tmp_path))

    non_found = copy.deepcopy(data)
    del non_found["book"]["parts"][0]["chapters"][0]["foundation"]
    assert any("must be a non-empty list" in e for e in build.validate_roadmap(non_found, tmp_path))

    write_text(
        tmp_path / "systems" / "alpha" / "chapters" / "01_silicon.md",
        "# Chapter 1 Digital Silicon\n\n::: info Upcoming in Chapter 1\nMore soon.\n:::\n",
    )
    assert any("stale '::: info Upcoming" in e for e in build.validate_roadmap(data, tmp_path))


