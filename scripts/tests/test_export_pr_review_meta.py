"""Unit tests for PR diff hunk line-range metadata exporter (`scripts/export_pr_review_meta.py`).

Purpose:
  Verify unified diff hunk interval parsing (`parse_unified_diff_ranges`, `merge_intervals`,
  `extract_new_path`), real-git metadata CLI serialization, and invalid CLI argument errors.

Usage:
  uv run --with-requirements requirements-dev.txt pytest -v scripts/tests/test_export_pr_review_meta.py

Invariants:
  - Runs exclusively against `tmp_path` git repos.
  - Uses public API functions exclusively with single-invariant assertions.
"""

from __future__ import annotations

import json
from pathlib import Path

import export_pr_review_meta
import pytest

from tests.conftest import init_git_repo, run_git


def test_parse_unified_diff_ranges_handles_hunks_and_deletions() -> None:
    """Verify unified diff parser extracts merged commentable/added intervals and skips deleted files."""
    sample_diff = "\n".join([
        "diff --git a/systems/brain/chapters/01.md b/systems/brain/chapters/01.md",
        "index 1111111..2222222 100644",
        "--- a/systems/brain/chapters/01.md",
        "+++ b/systems/brain/chapters/01.md",
        "@@ -10,3 +10,4 @@",
        " context A",
        "-old line",
        "+new line A",
        "+new line B",
        " context B",
        "@@ -40 +41,2 @@",
        "+tail one",
        "+tail two",
        "\\ No newline at end of file",
        "diff --git a/old.md b/old.md",
        "deleted file mode 100644",
        "--- a/old.md",
        "+++ /dev/null",
        "@@ -1,2 +0,0 @@",
        "-gone 1",
        "-gone 2",
        'diff --git "a/dir/with space.md" "b/dir/with space.md"',
        '--- "a/dir/with space.md"',
        '+++ "b/dir/with space.md"',
        "@@ -1 +1 @@",
        "-x",
        "+y",
    ])
    parsed = export_pr_review_meta.parse_unified_diff_ranges(sample_diff)
    assert parsed["systems/brain/chapters/01.md"]["commentable"] == [[10, 13], [41, 42]]
    assert parsed["systems/brain/chapters/01.md"]["added"] == [[11, 12], [41, 42]]
    assert "old.md" not in parsed
    assert parsed["dir/with space.md"]["added"] == [[1, 1]]
    assert export_pr_review_meta.merge_intervals([]) == []
    assert export_pr_review_meta.extract_new_path("") is None


def test_export_pr_review_meta_real_git_repo_and_cli(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify git diff integration on a temp repo, CLI file output, stdout output, and validation errors."""
    repo = tmp_path / "repo"
    target = repo / "chapter.md"
    target.parent.mkdir(parents=True)
    target.write_text("line1\nline2\nline3\nline4\nline5\n", encoding="utf-8")
    base_sha = init_git_repo(repo, commit_message="base") or ""

    target.write_text("line1\nline2-edited\nline3\nline4\nline5\nline6-added\n", encoding="utf-8")
    run_git(repo, "add", "chapter.md")
    run_git(repo, "commit", "-m", "head")
    head_sha = run_git(repo, "rev-parse", "HEAD")

    out_file = tmp_path / "out" / "meta.json"
    common = [
        "--pr", "42",
        "--repo", "Ethanex8/apex",
        "--base-sha", base_sha,
        "--head-sha", head_sha,
        "--repo-root", str(repo),
    ]
    assert export_pr_review_meta.main([*common, "--out", str(out_file)]) == 0
    payload = json.loads(out_file.read_text(encoding="utf-8"))
    assert payload["enabled"] is True
    assert payload["prNumber"] == 42
    assert payload["prUrl"] == "https://github.com/Ethanex8/apex/pull/42"
    assert payload["files"]["chapter.md"]["added"] == [[2, 2], [6, 6]]

    assert export_pr_review_meta.main(common) == 0
    assert '"prNumber": 42' in capsys.readouterr().out

    for bad_args in (
        ["--pr", "0", "--repo", "Ethanex8/apex", "--base-sha", base_sha, "--head-sha", head_sha, "--repo-root", str(repo)],
        ["--pr", "1", "--repo", "badslug", "--base-sha", base_sha, "--head-sha", head_sha, "--repo-root", str(repo)],
        ["--pr", "1", "--repo", "Ethanex8/apex", "--base-sha", "bad!", "--head-sha", head_sha, "--repo-root", str(repo)],
        ["--pr", "1", "--repo", "Ethanex8/apex", "--base-sha", base_sha, "--head-sha", "bad!", "--repo-root", str(repo)],
        ["--pr", "1", "--repo", "Ethanex8/apex", "--base-sha", "deadbeef", "--head-sha", head_sha, "--repo-root", str(repo)],
    ):
        assert export_pr_review_meta.main(bad_args) == 1
