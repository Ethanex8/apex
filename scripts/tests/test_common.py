"""Unit tests for shared stdlib utilities in `scripts/_common.py`.

Purpose:
  Cover path/root normalization, YAML frontmatter and CommonMark §4.5 fence scanning,
  stdlib `roadmap.yaml` `book.parts` parsing (including `part-*` and `appendices:` resets),
  GitHub slug validation, unified `git`/`gh` subprocess wrappers, and stderr formatting.

Usage:
  pytest -v scripts/tests/test_common.py

Invariants:
  - Runs strictly against `tmp_path` fixtures and synthetic `FakeProc` stubs.
  - Imports `_common` using stdlib only (zero third-party dependencies in `_common.py`).
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import _common
import pytest

from tests.conftest import FakeProc, init_git_repo, write_text


def test_common_path_and_slug_validation(tmp_path: Path) -> None:
    """Verify resolve_root, resolve_repo_target containment, require_executable, and validate_repo_slug."""
    default_dir = tmp_path / "default"
    default_dir.mkdir()
    assert _common.resolve_root(None, default_dir) == default_dir.resolve()
    assert _common.resolve_root(tmp_path, default_dir) == tmp_path.resolve()

    chap_dir = tmp_path / "systems" / "brain" / "chapters"
    chap_dir.mkdir(parents=True)
    target = write_text(tmp_path / "systems" / "brain" / "sim" / "alu.py", "X = 1\n")
    assert _common.resolve_repo_target(chap_dir, tmp_path, "@/systems/brain/sim/alu.py") == target.resolve()
    assert _common.resolve_repo_target(chap_dir, tmp_path, "../sim/alu.py") == target.resolve()
    assert _common.resolve_repo_target(chap_dir, tmp_path, "/etc/passwd") is None
    assert _common.resolve_repo_target(chap_dir, tmp_path, "../../../../outside.py") is None
    assert _common.relativize_path(target, tmp_path) == Path("systems/brain/sim/alu.py")
    assert _common.relativize_path(Path("/outside/other.py"), tmp_path) == Path("/outside/other.py")

    assert _common.validate_repo_slug("Ethanex8/apex") == "Ethanex8/apex"
    for bad in ("noslash", "owner/.", "../repo", "owner/repo/extra"):
        with pytest.raises(ValueError, match="Invalid --repo"):
            _common.validate_repo_slug(bad)

    assert _common.require_executable("gh", which_fn=lambda n: f"/usr/bin/{n}") == "/usr/bin/gh"
    with pytest.raises(RuntimeError, match="Missing required 'gh'"):
        _common.require_executable("gh", which_fn=lambda _n: None)


def test_common_markdown_fences_frontmatter_and_hunk_span() -> None:
    """Verify CommonMark §4.5 fences, closed YAML frontmatter splits, and unified diff spans."""
    assert _common.split_yaml_frontmatter(["no frontmatter"]) is None
    assert _common.split_yaml_frontmatter(["---", "unclosed: 1"]) is None
    fm = _common.split_yaml_frontmatter(["---", "id: c1", "---", "body line"])
    assert fm is not None
    assert fm.frontmatter_lines == ("id: c1",)
    assert fm.body_lines == ("body line",)

    # Backtick info string on a would-be close does not close an active backtick fence (CommonMark §4.5).
    md = list(_common.iter_markdown_lines(["```python", "x = 1", "```not-a-close", "```", "$$", "a+b", "$$"], track_math=True))
    assert md[1].in_fence is True
    assert md[2].in_fence is True
    assert md[2].fence_toggled is False
    assert md[3].fence_toggled is True
    assert md[5].in_math is True

    assert _common.parse_hunk_new_span("@@ -4 +9 @@") == (9, 1)
    assert _common.parse_hunk_new_span("@@ -1,3 +12,0 @@") == (12, 0)
    assert _common.parse_hunk_new_span("not a hunk") is None


def test_common_parse_roadmap_book_chapters_edges(tmp_path: Path) -> None:
    """Verify stdlib YAML parser flushes on part transitions, appendices, and synthetic slug fixtures."""
    roadmap = write_text(
        tmp_path / "roadmap.yaml",
        "systems:\n  - id: brain\n"
        "book:\n  parts:\n"
        "    - id: part-1\n      system: brain\n      chapters:\n"
        "        - id: ch-01\n          slug: 01_isa\n          title: ISA\n"
        "          review_packs:\n            - digital_hw\n"
        "          summary: Binary math\n            - stray_list_ignored\n"
        "    - id: part-2\n      chapters:\n"
        "        - id: ch-02\n          slug: 02_logic\n          title: Logic\n"
        "      appendices:\n        - id: app-1\n          slug: rv32_ref\n"
        "trailing_key: 1\n",
    )
    chaps = _common.parse_roadmap_book_chapters(roadmap)
    assert len(chaps) == 2
    assert chaps[0].system == "brain"
    assert chaps[0].review_packs == ("digital_hw",)
    assert chaps[1].system == ""

    synth = write_text(tmp_path / "synth.yaml", "book:\n  parts:\n    - system: limb\n      slug: 01_kin\n      slug: 02_dyn\n")
    synth_chaps = _common.parse_roadmap_book_chapters(synth)
    assert [c.slug for c in synth_chaps] == ["01_kin", "02_dyn"]


def test_common_cli_git_gh_and_stderr_helpers(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Verify run_git/run_gh_command error/timeout contracts, .git guard, and print_error_list."""
    with pytest.raises(RuntimeError, match="boom failed: err detail"):
        _common.run_gh_command(
            ["api", "x"],
            timeout_s=5.0,
            error_context="boom failed",
            which_fn=lambda _n: "/bin/gh",
            run_fn=lambda *_a, **_kw: FakeProc(returncode=1, stderr="err detail"),
        )

    def _timeout(*_a: object, **_kw: object) -> FakeProc:
        """Raise subprocess.TimeoutExpired to test fail-fast timeout formatting."""
        raise subprocess.TimeoutExpired(cmd="gh", timeout=2.5)

    with pytest.raises(RuntimeError, match="poll timed out after 2.5s"):
        _common.run_gh_command(["api", "x"], timeout_s=2.5, error_context="poll", which_fn=lambda _n: "/bin/gh", run_fn=_timeout)

    # Without `.git`, git helpers return empty immediately without invoking git.
    assert _common.git_untracked_files(tmp_path, ["a.py"]) == set()
    assert _common.git_changed_files(tmp_path, "HEAD", ["a.py"]) == set()

    write_text(tmp_path / "tracked.py", "a = 1\n")
    base_sha = init_git_repo(tmp_path, commit_message="init")
    assert base_sha is not None
    write_text(tmp_path / "tracked.py", "a = 2\n")
    write_text(tmp_path / "untracked.py", "b = 3\n")
    assert _common.git_untracked_files(tmp_path, ["untracked.py"]) == {"untracked.py"}
    assert _common.git_changed_files(tmp_path, base_sha, ["tracked.py", "untracked.py"]) == {"tracked.py", "untracked.py"}

    assert _common.print_error_list("FAILED:", ["first", "second"]) == 1
    err_out = capsys.readouterr().err
    assert "FAILED:" in err_out
    assert "  - first" in err_out
