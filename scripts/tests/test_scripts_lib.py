"""Unit tests for shared stdlib utilities under `scripts/lib/`.

Purpose:
  Cover `lib.enums`, `lib.paths`, `lib.markdown`, `lib.roadmap_parser`, `lib.vcs`,
  `lib.github_api`, and `lib.cli` including CommonMark §4.5 fences, YAML frontmatter,
  path-containment guards, and fail-fast `git`/`gh` subprocess wrappers.

Usage:
  uv run --with-requirements requirements-dev.txt pytest -v scripts/tests/test_scripts_lib.py

Invariants:
  - Runs strictly against `tmp_path` fixtures and synthetic `FakeProc` stubs.
  - Zero cross-module `_private` accesses or third-party dependencies.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from lib.cli import print_error_list, write_json_output
from lib.enums import (
    BookGate,
    CodeGate,
    FeedbackSource,
    HeadingLevel,
    RubricKey,
    StepMode,
    StepStatus,
    ViewportName,
    WatchExitCode,
)
from lib.github_api import (
    author_login,
    extract_user_map,
    fetch_gh_json,
    fetch_gh_object,
    is_bot_account,
    require_gh_bin,
    resolve_repo_slug,
    run_gh_command,
)
from lib.markdown import (
    iter_markdown_lines,
    parse_frontmatter_dict,
    split_yaml_frontmatter,
)
from lib.paths import (
    chapter_md_path,
    discover_chapter_files,
    relativize_path,
    resolve_repo_target,
    resolve_root,
)
from lib.roadmap_parser import parse_roadmap_book_chapters
from lib.vcs import (
    git_changed_files,
    git_untracked_files,
    parse_hunk_new_span,
    require_executable,
    validate_repo_slug,
)

from tests.conftest import FakeProc, init_git_repo, write_text


def test_lib_enums_and_paths_validation(tmp_path: Path) -> None:
    """Verify canonical enum values, root resolution, target containment, and slug guards."""
    assert StepMode.COUCH == "couch"
    assert StepStatus.APPROVED == "approved"
    assert RubricKey.COMPANION_EDITOR == "companion_editor"
    assert FeedbackSource.INLINE == "inline"
    assert WatchExitCode.TIMEOUT == 2
    assert ViewportName.DESKTOP == "desktop"
    assert HeadingLevel.H2 == 2
    assert BookGate.ALLOW_LONG_SLICE == "allow-long-slice"
    assert CodeGate.ALLOW_LOCAL_IMPORT == "allow-local-import"

    default_dir = tmp_path / "default"
    default_dir.mkdir()
    assert resolve_root(None, default_dir) == default_dir.resolve()
    assert resolve_root(tmp_path, default_dir) == tmp_path.resolve()

    chap_dir = tmp_path / "systems" / "brain" / "chapters"
    chap_dir.mkdir(parents=True)
    target = write_text(tmp_path / "systems" / "brain" / "sim" / "alu.py", "X = 1\n")
    expected_chap = write_text(chapter_md_path("brain", "01_isa", tmp_path), "# Ch1\n")
    assert discover_chapter_files(tmp_path) == [expected_chap.resolve()]
    assert resolve_repo_target(chap_dir, tmp_path, "@/systems/brain/sim/alu.py") == target.resolve()
    assert resolve_repo_target(chap_dir, tmp_path, "../sim/alu.py") == target.resolve()
    assert resolve_repo_target(chap_dir, tmp_path, "/etc/passwd") is None
    assert resolve_repo_target(chap_dir, tmp_path, "../../../../outside.py") is None
    assert relativize_path(target, tmp_path) == Path("systems/brain/sim/alu.py")
    assert relativize_path(Path("/outside/other.py"), tmp_path) == Path("/outside/other.py")

    assert validate_repo_slug("Ethanex8/apex") == "Ethanex8/apex"
    for bad in ("noslash", "owner/.", "../repo", "owner/repo/extra"):
        with pytest.raises(ValueError, match="Invalid --repo"):
            validate_repo_slug(bad)

    assert require_executable("gh", which_fn=lambda n: f"/usr/bin/{n}") == "/usr/bin/gh"
    with pytest.raises(RuntimeError, match="Missing required 'gh'"):
        require_executable("gh", which_fn=lambda _n: None)


def test_lib_markdown_fences_frontmatter_and_hunk_span() -> None:
    """Verify CommonMark §4.5 fences, frontmatter parsing/errors, and unified diff spans."""
    assert split_yaml_frontmatter(["no frontmatter"]) is None
    assert split_yaml_frontmatter(["---", "unclosed: 1"]) is None
    fm = split_yaml_frontmatter(["---", "id: c1", "---", "body line"])
    assert fm is not None
    assert fm.frontmatter_lines == ("id: c1",)
    assert fm.body_lines == ("body line",)

    meta, body = parse_frontmatter_dict("---\nid: c1\n---\n\nPassage text.\n", "good/c1.md")
    assert meta == {"id": "c1"}
    assert body == "Passage text."
    with pytest.raises(ValueError, match="missing YAML frontmatter"):
        parse_frontmatter_dict("Plain body", "bad/missing.md")
    with pytest.raises(ValueError, match="unclosed frontmatter"):
        parse_frontmatter_dict("---\nid: c1\nno_close: true\n", "bad/unclosed.md")

    # Backtick info string on a would-be close does not close an active backtick fence (CommonMark §4.5).
    md = list(
        iter_markdown_lines(
            ["```python", "x = 1", "```not-a-close", "```", "$$", "a+b", "$$"],
            track_math=True,
        )
    )
    assert md[1].in_fence is True
    assert md[2].in_fence is True
    assert md[2].fence_toggled is False
    assert md[3].fence_toggled is True
    assert md[5].in_math is True

    assert parse_hunk_new_span("@@ -4 +9 @@") == (9, 1)
    assert parse_hunk_new_span("@@ -1,3 +12,0 @@") == (12, 0)
    assert parse_hunk_new_span("not a hunk") is None


def test_lib_roadmap_parser_edges(tmp_path: Path) -> None:
    """Verify stdlib YAML parser flushes on part transitions, appendices, and synthetic fixtures."""
    roadmap = write_text(
        tmp_path / "roadmap.yaml",
        "systems:\n  - id: brain\n"
        "# comment ignored\n"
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
    chaps = parse_roadmap_book_chapters(roadmap)
    assert len(chaps) == 2
    assert chaps[0].system == "brain"
    assert chaps[0].review_packs == ("digital_hw",)
    assert chaps[1].system == ""

    synth = write_text(
        tmp_path / "synth.yaml",
        "book:\n  parts:\n    - system: limb\n      slug: 01_kin\n      slug: 02_dyn\n",
    )
    assert [c.slug for c in parse_roadmap_book_chapters(synth)] == ["01_kin", "02_dyn"]


def test_lib_github_api_helpers() -> None:
    """Verify `run_gh_command`, `fetch_gh_json`, `fetch_gh_object`, and user helpers."""
    with pytest.raises(RuntimeError, match="boom failed: err detail"):
        run_gh_command(
            ["api", "x"],
            timeout_s=5.0,
            error_context="boom failed",
            which_fn=lambda _n: "/bin/gh",
            run_fn=lambda *_a, **_kw: FakeProc(returncode=1, stderr="err detail"),
        )

    def _timeout(*_a: object, **_kw: object) -> FakeProc:
        """Raise subprocess.TimeoutExpired to verify timeout formatting."""
        raise subprocess.TimeoutExpired(cmd="gh", timeout=2.5)

    with pytest.raises(RuntimeError, match="poll timed out after 2.5s"):
        run_gh_command(
            ["api", "x"],
            timeout_s=2.5,
            error_context="poll",
            which_fn=lambda _n: "/bin/gh",
            run_fn=_timeout,
        )

    assert require_gh_bin(which_fn=lambda _n: "/usr/bin/gh") == "/usr/bin/gh"
    assert (
        resolve_repo_slug(
            which_fn=lambda _n: "/bin/gh",
            run_fn=lambda cmd, **_kw: FakeProc(cmd, 0, "Ethanex8/apex\n"),
        )
        == "Ethanex8/apex"
    )
    with pytest.raises(RuntimeError, match="Failed to detect GitHub repository: unknown error"):
        resolve_repo_slug(which_fn=lambda _n: "/bin/gh", run_fn=lambda cmd, **_kw: FakeProc(cmd, 0, ""))
    with pytest.raises(RuntimeError, match="non-object"):
        fetch_gh_object(
            "repos/a/b/pulls/1",
            which_fn=lambda _n: "/bin/gh",
            run_fn=lambda cmd, **_kw: FakeProc(cmd, 0, "[]"),
        )
    with pytest.raises(RuntimeError, match="Invalid JSON"):
        fetch_gh_object(
            "repos/a/b/pulls/1",
            which_fn=lambda _n: "/bin/gh",
            run_fn=lambda cmd, **_kw: FakeProc(cmd, 0, "{bad"),
        )
    assert fetch_gh_object(
        "repos/a/b/pulls/1",
        which_fn=lambda _n: "/bin/gh",
        run_fn=lambda cmd, **_kw: FakeProc(cmd, 0, json.dumps({"state": "open"})),
    ) == {"state": "open"}
    assert fetch_gh_json(
        "repos/a/b/empty",
        which_fn=lambda _n: "/bin/gh",
        run_fn=lambda cmd, **_kw: FakeProc(cmd, 0, ""),
    ) == []
    with pytest.raises(RuntimeError, match="Invalid JSON"):
        fetch_gh_json(
            "repos/a/b/bad",
            which_fn=lambda _n: "/bin/gh",
            run_fn=lambda cmd, **_kw: FakeProc(cmd, 0, "{bad"),
        )
    assert extract_user_map({"user": "bad"}) == {}
    assert author_login({}) == "unknown"
    assert is_bot_account({"type": "Bot"}) is True


def test_lib_vcs_git_and_cli_helpers(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify git helper fallbacks/change detection and CLI formatting/JSON output."""
    assert git_untracked_files(tmp_path, ["a.py"]) == set()
    assert git_changed_files(tmp_path, "HEAD", ["a.py"]) == set()

    write_text(tmp_path / "tracked.py", "a = 1\n")
    base_sha = init_git_repo(tmp_path, commit_message="init")
    assert base_sha is not None
    write_text(tmp_path / "tracked.py", "a = 2\n")
    write_text(tmp_path / "untracked.py", "b = 3\n")
    assert git_untracked_files(tmp_path, ["untracked.py"]) == {"untracked.py"}
    assert git_changed_files(tmp_path, base_sha, ["tracked.py", "untracked.py"]) == {
        "tracked.py",
        "untracked.py",
    }

    assert print_error_list("FAILED:", ["first", "second"]) == 1
    assert "  - first" in capsys.readouterr().err
    out_file = tmp_path / "out" / "data.json"
    write_json_output({"ok": True}, out_file)
    assert json.loads(out_file.read_text(encoding="utf-8")) == {"ok": True}
    write_json_output({"stdout": 1})
    assert '"stdout": 1' in capsys.readouterr().out
