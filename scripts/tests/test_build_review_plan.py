"""Unit tests for `scripts/build_review_plan.py`.

Purpose:
  Verify deterministic overlapping section sharding, Prior-Section Ledgers, widget/transclusion
  seams, pre-generated unified diff patches, `--code` AST/SV/Vue sharding, `--allow-stale-index`
  guards, scoped Round r+1 re-convergence, and JSON/Markdown CLI outputs.

Usage:
  pytest -v scripts/tests/test_build_review_plan.py

Invariants:
  - Runs strictly against `tmp_path` fixtures without mutating repository docs or chapters.
  - All test functions stay `<= 60` LOC.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import build_review_plan
import pytest

from tests.conftest import FakeProc, init_git_repo, write_text


def test_build_review_plan_sharding_ledgers_and_seams(tmp_path: Path) -> None:
    """Verify overlapping section shards, Prior-Section Ledgers, widget/slice seams, and diff guardian."""
    write_text(tmp_path / "book" / ".vitepress" / "theme" / "components" / "WidgetA.vue", "<template></template>\n")
    write_text(tmp_path / "systems" / "demo" / "sim" / "core.py", "def add(x: int) -> int:\n    return x + 1\n")
    chap = write_text(
        tmp_path / "systems" / "demo" / "chapters" / "01_intro.md",
        "# Intro Chapter\n\nOpening **Alpha Term** with `op_a` and $U_N(x) = \\lfloor x \\rfloor$.\n"
        "```markdown\n## Fake Heading Inside Fence\n<IgnoredWidget />\n```\n"
        "## 1. Base Concepts\n### First Topic\n"
        "Introduce **Beta Term** and `op_b`.\n"
        "### Second Topic\n"
        "<WidgetA />\n"
        "```mermaid\nflowchart TD\n    A --> B\n```\n"
        "<<< @/systems/demo/sim/core.py#L1-L2\n"
        + ("Filler line for section splitting.\n" * 12)
        + "## 2. Advanced System\n"
        "### Deep Dive\n"
        "<MissingWidget />\n"
        "<<< ../sim/core.py#L1-L2\n"
        "<<< /outside/root/external.py#L1-L3\n",
    )
    plan = build_review_plan.build_review_plan(
        chap, root_dir=tmp_path, target_lines=12, overlap_lines=4, base_ref="HEAD~1"
    )
    assert len(plan.shards) >= 3
    assert plan.shards[0].overlap_prev is None
    assert plan.shards[0].overlap_next is not None
    assert plan.shards[1].overlap_prev is not None
    assert "WidgetA.vue" in plan.shards[1].widgets[0]
    assert "mermaid (flowchart TD)" in plan.shards[1].mermaids[0]
    assert "systems/demo/sim/core.py#L1-L2" in plan.shards[1].transclusions[0]
    assert any("Alpha Term" in t.prompt and "`op_a`" in t.prompt for t in plan.tasks if "Shard 2" in t.role)
    assert any("U_N" in t.prompt and "\\lfloor" in t.prompt for t in plan.tasks if "Shard 2" in t.role)
    shard1_ed = next(t for t in plan.tasks if t.role.startswith("Companion Editor (Shard 1/"))
    shard2_ed = next(t for t in plan.tasks if t.role.startswith("Companion Editor (Shard 2/"))
    assert "Chapter Scope Anchor" not in shard1_ed.prompt
    assert "Chapter Scope Anchor `systems/demo/chapters/01_intro.md#L1-L" in shard2_ed.prompt
    assert any(f.startswith("systems/demo/chapters/01_intro.md#L1-L") for f in shard2_ed.allowed_files)
    assert any("<unresolved:MissingWidget.vue>" in w for w in plan.shards[-1].widgets)
    vis_task = next(t for t in plan.tasks if t.role == "Visual & Schematic Critic")
    assert "WidgetA.vue" in vis_task.prompt
    assert "mermaid (flowchart TD)" in vis_task.prompt
    assert "book/.vitepress/theme/components/WidgetA.vue" in vis_task.allowed_files
    diff_task = next(t for t in plan.tasks if t.role == "Diff & Flow Regression Guardian")
    assert diff_task.type_name == "research"
    assert ".cache/review-diff/01_intro.patch" in diff_task.allowed_files
    assert (tmp_path / ".cache" / "review-diff" / "01_intro.patch").is_file()


def test_build_review_plan_diff_patch_generation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify git-backed pre-generated unified diff patch creation, untracked files, and PNG freshness."""
    chap = write_text(tmp_path / "systems" / "demo" / "chapters" / "01_git.md", "# Git\n\nBaseline prose.\n")
    untracked_vue = write_text(
        tmp_path / "book" / ".vitepress" / "theme" / "components" / "NewWidget.vue",
        "<template><svg /></template>\n",
    )
    (tmp_path / ".git").mkdir()

    def _fake_git_diff(cmd: list[str], **_kw: object) -> FakeProc:
        """Simulate git diff, untracked ls-files, and bad-ref errors."""
        if "bad-ref" in cmd:
            return FakeProc(cmd, 128, "", "fatal: bad revision")
        if "ls-files" in cmd:
            return FakeProc(cmd, 0, "book/.vitepress/theme/components/NewWidget.vue\n", "")
        return FakeProc(cmd, 0, "+Updated prose.\n", "")

    monkeypatch.setattr(build_review_plan.subprocess, "run", _fake_git_diff)
    plan = build_review_plan.build_review_plan(chap, root_dir=tmp_path, base_ref="HEAD~1")
    patch_txt = (tmp_path / ".cache" / "review-diff" / "01_git.patch").read_text(encoding="utf-8")
    assert "+Updated prose." in patch_txt
    assert "+++ b/book/.vitepress/theme/components/NewWidget.vue" in patch_txt
    editor_task = next(t for t in plan.tasks if t.role.startswith("Companion Editor"))
    assert "opening theory" not in editor_task.prompt.lower()
    vis_task = next(t for t in plan.tasks if t.role == "Visual & Schematic Critic")
    assert "MISSING" in vis_task.prompt
    shot_dir = write_text(tmp_path / ".cache" / "visual-audit" / "demo__01_git" / "widget_0.png", "png").parent
    write_text(shot_dir / "widget_0_dark.png", "png_dark")
    write_text(tmp_path / "book" / ".vitepress" / "theme" / "custom.css", "body{}")
    old_t = shot_dir.joinpath("widget_0.png").stat().st_mtime - 50
    for item in (tmp_path / "book" / ".vitepress" / "theme" / "custom.css", untracked_vue, chap):
        os.utime(item, (old_t, old_t))
    fresh_plan = build_review_plan.build_review_plan(chap, root_dir=tmp_path)
    assert "FRESH (2 PNGs, 1 dark)" in next(t for t in fresh_plan.tasks if t.role == "Visual & Schematic Critic").prompt
    os.utime(chap, (old_t + 100, old_t + 100))
    stale_plan = build_review_plan.build_review_plan(chap, root_dir=tmp_path)
    assert "STALE" in next(t for t in stale_plan.tasks if t.role == "Visual & Schematic Critic").prompt
    monkeypatch.setattr(build_review_plan, "ROOT_DIR", tmp_path)
    assert build_review_plan.main(["--chapter", str(chap), "--base-ref", "bad-ref"]) == 1


def test_build_review_plan_code_sharding_and_freshness(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify --code AST/SV/C/Vue sharding, CHAPTER_INDEX staleness guard, and ledger overflow markers."""
    write_text(tmp_path / "systems" / "demo" / "README.md", "# Demo Spec\n")
    big_py = write_text(
        tmp_path / "systems" / "demo" / "sim" / "engine.py",
        '"""Engine."""\nCONST = 1\n\ndef f1() -> int:\n    return 1\n\n'
        "def f2() -> int:\n    x = 1\n    y = 2\n    return x + y\n",
    )
    write_text(tmp_path / "systems" / "demo" / "tb" / "test_engine.py", "def test_ok() -> None:\n    assert True\n")
    sv_file = write_text(tmp_path / "systems" / "demo" / "rtl" / "alu.sv", "module a; endmodule\nmodule b; endmodule\n")
    vue_file = write_text(tmp_path / "book" / "W.vue", "<script setup>\nconst x = 1\n</script>\n<template><div /></template>\n")

    code_plan = build_review_plan.build_review_plan(
        code_paths=[big_py, sv_file, vue_file], root_dir=tmp_path, target_lines=5
    )
    assert code_plan.chapter is None
    assert code_plan.slug == "code_engine"
    assert any("Architecture & Spec-Correctness Auditor" in t.role for t in code_plan.tasks)
    assert any("systems/demo/README.md" in t.allowed_files for t in code_plan.tasks)
    assert any("systems/demo/tb/test_engine.py" in t.allowed_files for t in code_plan.tasks)

    chap = write_text(tmp_path / "systems" / "demo" / "chapters" / "01_c.md", "# Demo\n\n" + "\n".join(f"**T{i}** `c{i}`" for i in range(12)))
    write_text(tmp_path / "docs" / "CHAPTER_INDEX.md", "# Stale\n")
    with pytest.raises(RuntimeError, match="CHAPTER_INDEX.md is missing or stale"):
        build_review_plan.build_review_plan(chap, root_dir=tmp_path)

    monkeypatch.setattr(build_review_plan, "MAX_LEDGER_ITEMS", 3)
    monkeypatch.setattr(build_review_plan, "ROOT_DIR", tmp_path)
    chap.write_text(
        "# Demo\n\n## First\n" + "\n".join(f"**T{i}** `c{i}`" for i in range(6)) + "\n## Next\nBody.\n",
        encoding="utf-8",
    )
    ov_plan = build_review_plan.build_review_plan(chap, root_dir=tmp_path, target_lines=5, allow_stale_index=True)
    assert any("(+3 more)" in t.prompt for t in ov_plan.tasks if "Shard 2" in t.role)
    assert build_review_plan.main(["--code", str(big_py), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["slug"] == "code_engine"
    assert build_review_plan.main([]) == 1


def test_build_review_plan_scoped_round_r_plus_1(tmp_path: Path) -> None:
    """Verify --changed-since narrows local prose fixes while cascading structural/visual changes."""
    chap = write_text(
        tmp_path / "systems" / "demo" / "chapters" / "01_scope.md",
        "# Scope\n\nIntro **RootTerm**.\n\n"
        "## 1. One\nLine A.\nLine B.\nLine C.\n\n"
        "## 2. Two\nLine D.\nLine E.\nLine F.\n\n"
        "## 3. Three\nLine G.\nLine H.\n",
    )
    py_mod = write_text(tmp_path / "systems" / "demo" / "sim" / "m.py", "def a() -> int:\n    return 1\n\ndef b() -> int:\n    return 2\n")
    base_sha = init_git_repo(tmp_path, commit_message="base")
    assert base_sha is not None

    chap.write_text(chap.read_text(encoding="utf-8").replace("Line E.", "Line E polished."), encoding="utf-8")
    p_local = build_review_plan.build_review_plan(
        chap, code_paths=[py_mod, py_mod], root_dir=tmp_path, target_lines=5, overlap_lines=0, base_ref=base_sha, changed_since=base_sha
    )
    assert p_local.shards[1].overlap_prev is None
    assert p_local.shards[1].overlap_next is None
    assert len(p_local.code_files) == 1
    roles_local = [t.role for t in p_local.tasks]
    assert "Companion Editor (Shard 2/3)" in roles_local
    assert "Companion Editor (Shard 1/3)" not in roles_local
    assert "Visual & Schematic Critic" not in roles_local
    assert "Diff & Flow Regression Guardian" in roles_local

    chap.write_text(chap.read_text(encoding="utf-8").replace("Line A.", "Define **NewTerm**."), encoding="utf-8")
    p_struct = build_review_plan.build_review_plan(
        chap, root_dir=tmp_path, target_lines=5, overlap_lines=0, base_ref=base_sha, changed_since=base_sha
    )
    roles_struct = [t.role for t in p_struct.tasks]
    assert "Companion Editor (Shard 3/3)" in roles_struct
    with pytest.raises(ValueError, match="--target-lines"):
        build_review_plan.build_review_plan(chap, root_dir=tmp_path, target_lines=0)
    with pytest.raises(ValueError, match="--overlap-lines"):
        build_review_plan.build_review_plan(chap, root_dir=tmp_path, overlap_lines=-1)


def test_build_review_plan_edge_cases_and_cli(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify no-H2 chapters, oversized H2 without H3, JSON/Markdown CLI, and missing files."""
    chap = write_text(
        tmp_path / "chap.md",
        "Intro without headings.\n"
        "## Giant Unsplit\n"
        "```python\n### ignored fence\n**Ignored** `ignored`\n```\n"
        + "\n".join(f"**Term{i}** and `tok_{i}`" for i in range(20))
        + "\n## Tail\nDone.\n",
    )
    no_h2 = write_text(tmp_path / "plain.md", "Just lines.\nZero H2.\n")
    plain_plan = build_review_plan.build_review_plan(no_h2, root_dir=tmp_path)
    assert len(plain_plan.shards) == 1
    assert "Prior-Section Ledger: (none" in plain_plan.tasks[0].prompt

    giant_plan = build_review_plan.build_review_plan(chap, root_dir=tmp_path, target_lines=10)
    assert len(giant_plan.shards) == 2
    monkeypatch.setattr(build_review_plan, "ROOT_DIR", tmp_path)
    default_root_plan = build_review_plan.build_review_plan(chap)
    assert default_root_plan.chapter == "chap.md"
    assert build_review_plan.main(["--chapter", str(chap), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["slug"] == "chap"
    assert build_review_plan.main(["--chapter", str(chap)]) == 0
    assert "## Frozen Subagent Prompts" in capsys.readouterr().out
    assert build_review_plan.main(["--chapter", str(tmp_path / "missing.md")]) == 1
