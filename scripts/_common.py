#!/usr/bin/env python3
"""Shared stdlib-only constants, parsers, Markdown scanners, and git/gh helpers for `scripts/`.

Purpose:
  Centralize duplicated repository-root resolution, `roadmap.yaml` outline parsing,
  Markdown fence/math scanning, YAML frontmatter splitting, `git`/`gh` subprocess
  wrappers, and CLI error/JSON output helpers across `scripts/*.py`.

Usage:
  from _common import ROOT_DIR, iter_markdown_lines, parse_roadmap_book_chapters

Invariants:
  - Remains 100% Python stdlib-only so bare-`python3` gates stay zero-dependency.
  - Accepts injectable `which_fn` / `run_fn` callbacks so unit tests monkeypatching
    caller modules' `shutil.which` or `subprocess.run` continue to work unchanged.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT_DIR = SCRIPT_DIR.parent

VUE_COMPONENTS_REL = Path("book/.vitepress/theme/components")
WRITING_RUBRICS_REL = Path(".agents/skills/technical-writing-author/references")
WRITING_RUBRIC_FILES: dict[str, str] = {
    "cold_reader": "rubric_cold_reader.md",
    "math_editor": "rubric_math_editor.md",
    "macro_critic": "rubric_macro_critic.md",
    "visual_critic": "rubric_visual_critic.md",
    "diff_guardian": "rubric_diff_guardian.md",
}

H1_RE = re.compile(r"^#\s+(.+)$")
H2_RE = re.compile(r"^##\s+(.+)$")
H3_RE = re.compile(r"^###\s+(.+)$")
FENCE_OPEN_RE = re.compile(r"^(`{3,}|~{3,})(.*)$")
# Match an even (0 or 2) run of preceding backslashes so `\$` and `\\\$` stay escaped while `\\$math$` matches.
_UNESCAPED_DOLLAR_PREFIX = r"(?:(?<!\\)|(?<=[^\\]\\\\)|(?<=^\\\\))"
INLINE_MATH_RE = re.compile(
    rf"{_UNESCAPED_DOLLAR_PREFIX}\$\$(?:\\.|[^$])*?(?:(?<!\\)|(?<=[^\\]\\\\))\$\$"
    rf"|{_UNESCAPED_DOLLAR_PREFIX}\$(?:\\.|[^$\\])*?(?:(?<!\\)|(?<=[^\\]\\\\))\$"
)
# Require leading non-backslash/alnum boundary on variables so `\sum_{...}` / `\log_2` are not clipped.
_LATEX_SUB_SUPER = (
    r"(?:_\{(?:[^{}]|\{[^{}]*\})+\}|_[A-Za-z0-9]+)"
    r"(?:\^(?:\{(?:[^{}]|\{[^{}]*\})+\}|[A-Za-z0-9]+))?"
)
_LATEX_GREEK_CMD = (
    r"\\(?:[Aa]lpha|[Bb]eta|[Gg]amma|[Dd]elta|[Ee]psilon|[Zz]eta|[Ee]ta|[Tt]heta|"
    r"[Ii]ota|[Kk]appa|[Ll]ambda|[Mm]u|[Nn]u|[Xx]i|[Pp]i|[Rr]ho|[Ss]igma|[Tt]au|"
    r"[Uu]psilon|[Pp]hi|[Cc]hi|[Pp]si|[Oo]mega)"
)
MATH_SYMBOL_RE = re.compile(
    rf"\\operatorname\{{[A-Za-z0-9_]+\}}"
    rf"|\\(?:land|lor|lnot|oplus|gcd|lfloor|rfloor|lceil|rceil|pmod|bmod)\b"
    rf"|{_LATEX_GREEK_CMD}{_LATEX_SUB_SUPER}"
    rf"|(?<![\\A-Za-z0-9])[A-Za-z][A-Za-z0-9]*{_LATEX_SUB_SUPER}"
)
VUE_TAG_RE = re.compile(r"^<([A-Z][A-Za-z0-9]*)(?:\s*/>|\s|>).*$")
TRANSCLUDE_SLICE_RE = re.compile(
    r"^<<<\s+(@/[^\s{#\[]+|\.\.?/[^\s{#\[]+)(?:#L(\d+)(?:-L?(\d+))?)?"
)
REPO_SLUG_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
DIFF_HUNK_RE = re.compile(
    r"^@@\s+-\d+(?:,\d+)?\s+\+(?P<new_start>\d+)(?:,(?P<new_count>\d+))?\s+@@"
)

# Stdlib `roadmap.yaml` `book.parts` line-parser patterns (avoids PyYAML in CI book gates).
_YAML_TOP_KEY_RE = re.compile(r"^[a-z_]+:")
_YAML_APPENDICES_RE = re.compile(r"^\s+appendices:\s*$")
_YAML_SYSTEM_RE = re.compile(r"^\s+system:\s*([a-z0-9_-]+)\s*$")
_YAML_LIST_ID_RE = re.compile(r"^\s+-\s+id:\s*([A-Za-z0-9_-]+)\s*$")
_YAML_CHAP_ID_VALUE_RE = re.compile(r"^ch-\d+$")
_YAML_SLUG_RE = re.compile(r"^\s+(?:-\s+)?slug:\s*([a-z0-9_]+)\s*$")
_YAML_TITLE_RE = re.compile(r"^\s+title:\s*(.+?)\s*$")
_YAML_SUMMARY_RE = re.compile(r"^\s+summary:\s*(.+?)\s*$")
_YAML_PACKS_HDR_RE = re.compile(r"^\s+review_packs:\s*$")
_YAML_PACK_ITEM_RE = re.compile(r"^\s+-\s*([a-z0-9_]+)\s*$")


@dataclass(frozen=True)
class RoadmapChapter:
    """One chapter row parsed from `roadmap.yaml` `book.parts` using stdlib only."""

    chapter_id: str
    system: str
    slug: str
    title: str
    summary: str
    review_packs: tuple[str, ...] = ()


@dataclass
class _ChapterAccumulator:
    """Mutable builder for one `RoadmapChapter` entry during line-by-line YAML scanning."""

    system: str
    chapter_id: str = ""
    slug: str = ""
    title: str = ""
    summary: str = ""
    packs: list[str] = field(default_factory=list)

    def to_chapter(self) -> RoadmapChapter | None:
        """Return immutable `RoadmapChapter` if chapter carries a slug or ID, else None."""
        if not self.slug and not self.chapter_id:
            return None
        return RoadmapChapter(
            chapter_id=self.chapter_id,
            system=self.system,
            slug=self.slug,
            title=self.title,
            summary=self.summary,
            review_packs=tuple(self.packs),
        )


@dataclass(frozen=True)
class FrontmatterSplit:
    """Leading YAML `---` frontmatter lines and trailing Markdown body lines."""

    frontmatter_lines: tuple[str, ...]
    body_lines: tuple[str, ...]
    body_start_idx: int


@dataclass(frozen=True)
class MarkdownLine:
    """Single Markdown line annotated with fence-length-aware code and `$$` math state."""

    line_no: int
    raw: str
    stripped: str
    in_fence: bool
    fence_toggled: bool
    in_math: bool
    math_toggled: bool


def resolve_root(root_dir: Path | None = None, default: Path = ROOT_DIR) -> Path:
    """Return resolved repository root from explicit `root_dir` or fallback `default`."""
    return (root_dir or default).resolve()


def relativize_path(path: Path, root_dir: Path) -> Path:
    """Return `path` relative to `root_dir`, falling back to resolved `path` if outside."""
    resolved = path.resolve()
    resolved_root = root_dir.resolve()
    try:
        return resolved.relative_to(resolved_root)
    except ValueError:
        return resolved


def resolve_repo_target(base_dir: Path, root_dir: Path, raw_target: str) -> Path | None:
    """Resolve `@/...` repo-root or relative paths, returning None if outside `root_dir`."""
    resolved_root = root_dir.resolve()
    if raw_target.startswith("@/"):
        candidate = (resolved_root / raw_target[2:]).resolve()
    else:
        candidate = (base_dir.resolve() / raw_target).resolve()
    if not candidate.is_relative_to(resolved_root):
        return None
    return candidate


def discover_chapter_files(root_dir: Path | None = None, default: Path = ROOT_DIR) -> list[Path]:
    """Return sorted `systems/*/chapters/*.md` paths under `root_dir`."""
    return sorted(resolve_root(root_dir, default).glob("systems/*/chapters/*.md"))


def _flush_accumulator(
    acc: _ChapterAccumulator | None, out: list[RoadmapChapter]
) -> None:
    """Append finalized `RoadmapChapter` from `acc` to `out` when non-empty."""
    if acc is not None and (chap := acc.to_chapter()) is not None:
        out.append(chap)


def parse_roadmap_book_chapters(roadmap_path: Path) -> list[RoadmapChapter]:
    """Parse `book.parts` chapter metadata from `roadmap.yaml` without requiring PyYAML."""
    chapters: list[RoadmapChapter] = []
    in_book = False
    cur_sys = ""
    acc: _ChapterAccumulator | None = None
    reading_packs = False

    for raw in roadmap_path.read_text(encoding="utf-8").splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if _YAML_TOP_KEY_RE.match(raw):
            _flush_accumulator(acc, chapters)
            acc, cur_sys, in_book, reading_packs = None, "", raw.startswith("book:"), False
            continue
        if not in_book:
            continue
        if _YAML_APPENDICES_RE.match(raw):
            _flush_accumulator(acc, chapters)
            acc, cur_sys, in_book, reading_packs = None, "", False, False
        elif m := _YAML_SYSTEM_RE.match(raw):
            _flush_accumulator(acc, chapters)
            acc, cur_sys, reading_packs = None, m.group(1), False
        elif m := _YAML_LIST_ID_RE.match(raw):
            _flush_accumulator(acc, chapters)
            item_id = m.group(1)
            if _YAML_CHAP_ID_VALUE_RE.match(item_id):
                acc, reading_packs = _ChapterAccumulator(system=cur_sys, chapter_id=item_id), False
            else:
                # Non-chapter entries (e.g. `- id: part-2`) must clear prior chapter/system state.
                acc, cur_sys, reading_packs = None, "", False
        elif m := _YAML_SLUG_RE.match(raw):
            # Lightweight unit-test fixtures sometimes declare `slug:` without a preceding `- id: ch-NN`.
            if acc is None or acc.slug:
                _flush_accumulator(acc, chapters)
                acc = _ChapterAccumulator(system=cur_sys)
            acc.slug = m.group(1)
            reading_packs = False
        elif acc is not None:
            if m := _YAML_TITLE_RE.match(raw):
                acc.title = m.group(1)
                reading_packs = False
            elif m := _YAML_SUMMARY_RE.match(raw):
                acc.summary = m.group(1)
                reading_packs = False
            elif _YAML_PACKS_HDR_RE.match(raw):
                reading_packs = True
            elif reading_packs and (pm := _YAML_PACK_ITEM_RE.match(raw)):
                acc.packs.append(pm.group(1))
            else:
                reading_packs = False

    _flush_accumulator(acc, chapters)
    return chapters


def split_yaml_frontmatter(lines: Sequence[str]) -> FrontmatterSplit | None:
    """Split a closed leading `---` YAML frontmatter block, or return None if absent/unclosed."""
    if not lines or lines[0].strip() != "---":
        return None
    close_idx = next((i for i, ln in enumerate(lines[1:], start=1) if ln.strip() == "---"), None)
    if close_idx is None:
        return None
    return FrontmatterSplit(
        frontmatter_lines=tuple(lines[1:close_idx]),
        body_lines=tuple(lines[close_idx + 1 :]),
        body_start_idx=close_idx + 1,
    )


def update_fence_state(
    stripped: str, active_fence: tuple[str, int] | None
) -> tuple[tuple[str, int] | None, bool]:
    """Track fenced code block boundaries supporting arbitrary backtick/tilde lengths."""
    fm = FENCE_OPEN_RE.match(stripped)
    if not fm:
        return active_fence, False
    marker, info = fm.groups()
    if active_fence is None:
        # CommonMark §4.5: backtick fence info strings cannot contain backticks (prevents `` ```foo``` `` false opens).
        if marker[0] == "`" and "`" in info:
            return active_fence, False
        return (marker[0], len(marker)), True
    # CommonMark §4.5: closing fence must match char, be at least as long as opener, and carry no info string.
    if marker[0] == active_fence[0] and len(marker) >= active_fence[1] and not info.strip():
        return None, True
    return active_fence, False


def iter_markdown_lines(
    lines: Sequence[str], *, start_line: int = 1, track_math: bool = False
) -> Iterator[MarkdownLine]:
    """Yield `MarkdownLine` entries tracking fence-length-aware code blocks and optional `$$` math."""
    active_fence: tuple[str, int] | None = None
    in_math = False
    for idx, raw in enumerate(lines, start=start_line):
        stripped = raw.strip()
        active_fence, fence_toggled = update_fence_state(stripped, active_fence)
        in_fence = active_fence is not None
        math_toggled = False
        if track_math and not fence_toggled and not in_fence and stripped == "$$":
            in_math = not in_math
            math_toggled = True
        yield MarkdownLine(
            line_no=idx,
            raw=raw,
            stripped=stripped,
            in_fence=in_fence,
            fence_toggled=fence_toggled,
            in_math=in_math,
            math_toggled=math_toggled,
        )


def validate_repo_slug(repo: str) -> str:
    """Validate and normalize an `owner/repo` GitHub slug."""
    cleaned = repo.strip()
    if not REPO_SLUG_RE.match(cleaned):
        raise ValueError(f"Invalid --repo '{repo}' (expected owner/repo)")
    owner, name = cleaned.split("/", 1)
    if owner in {".", ".."} or name in {".", ".."}:
        raise ValueError(f"Invalid --repo '{repo}' (expected owner/repo)")
    return cleaned


def require_executable(
    name: str,
    *,
    error_message: str | None = None,
    which_fn: Callable[[str], str | None] = shutil.which,
) -> str:
    """Return resolved executable path for `name` or raise `RuntimeError`."""
    resolved = which_fn(name)
    if not resolved:
        raise RuntimeError(error_message or f"Missing required '{name}' on PATH")
    return resolved


def parse_hunk_new_span(hunk_header: str) -> tuple[int, int] | None:
    """Return `(new_start, new_count)` from a unified diff `@@ ... @@` header, or None."""
    hm = DIFF_HUNK_RE.match(hunk_header)
    if not hm:
        return None
    start = int(hm.group("new_start"))
    raw_count = hm.group("new_count")
    # Unified diff headers omit `,count` when a hunk affects exactly 1 line.
    count = int(raw_count) if raw_count is not None else 1
    return start, count


def _run_cli(
    tool: str,
    args: Sequence[str],
    *,
    timeout_s: float | None,
    error_context: str,
    which_fn: Callable[[str], str | None],
    run_fn: Callable[..., subprocess.CompletedProcess[str]],
) -> str:
    """Resolve `tool` via `which_fn`, run `<tool> <args...>`, and return stdout or raise `RuntimeError`."""
    exe_bin = require_executable(tool, error_message=f"Missing required '{tool}' CLI on PATH", which_fn=which_fn)
    run_kwargs: dict[str, object] = {"capture_output": True, "text": True, "check": False}
    if timeout_s is not None:
        run_kwargs["timeout"] = timeout_s
    try:
        proc = run_fn([exe_bin, *args], **run_kwargs)
    except subprocess.TimeoutExpired as exc:
        timeout_note = f" after {timeout_s:g}s" if timeout_s is not None else ""
        raise RuntimeError(f"{error_context} timed out{timeout_note}.") from exc
    if proc.returncode != 0:
        detail = proc.stderr.strip() or proc.stdout.strip() or f"unknown {tool} error"
        raise RuntimeError(f"{error_context}: {detail}")
    return proc.stdout


def _has_git_scope(repo_root: Path, pathspecs: Sequence[str]) -> bool:
    """Return True when `pathspecs` is non-empty inside an initialized git worktree."""
    # Guard `.git` up front so `git -C` inside isolated `tmp_path` test directories never walks up to the enclosing repo.
    return bool(pathspecs) and (repo_root / ".git").exists()


def _ls_untracked(
    repo_root: Path,
    pathspecs: Sequence[str],
    *,
    which_fn: Callable[[str], str | None],
    run_fn: Callable[..., subprocess.CompletedProcess[str]],
) -> set[str]:
    """Run `git ls-files --others` under `pathspecs` and return repo-relative path strings."""
    stdout = run_git(
        repo_root,
        "ls-files",
        "--others",
        "--exclude-standard",
        "--",
        *pathspecs,
        error_context="git ls-files failed",
        which_fn=which_fn,
        run_fn=run_fn,
    )
    return {ln.strip() for ln in stdout.splitlines() if ln.strip()}


def run_git(
    repo_root: Path,
    *args: str,
    timeout_s: float | None = None,
    error_context: str = "git command failed",
    which_fn: Callable[[str], str | None] = shutil.which,
    run_fn: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> str:
    """Invoke `git -C <repo_root> <args...>` with fail-fast error handling and return stdout."""
    return _run_cli(
        "git",
        ["-C", str(repo_root), *args],
        timeout_s=timeout_s,
        error_context=error_context,
        which_fn=which_fn,
        run_fn=run_fn,
    )


def git_untracked_files(
    repo_root: Path,
    pathspecs: Sequence[str],
    *,
    which_fn: Callable[[str], str | None] = shutil.which,
    run_fn: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> set[str]:
    """Return non-ignored untracked repo-relative paths under `pathspecs`."""
    if not _has_git_scope(repo_root, pathspecs):
        return set()
    return _ls_untracked(repo_root, pathspecs, which_fn=which_fn, run_fn=run_fn)


def git_changed_files(
    repo_root: Path,
    since_ref: str,
    pathspecs: Sequence[str],
    *,
    which_fn: Callable[[str], str | None] = shutil.which,
    run_fn: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> set[str]:
    """Return subset of `pathspecs` modified or untracked relative to `since_ref`."""
    if not _has_git_scope(repo_root, pathspecs):
        return set()
    diff_stdout = run_git(
        repo_root,
        "diff",
        "--name-only",
        since_ref,
        "--",
        *pathspecs,
        error_context=f"git diff --name-only failed for '{since_ref}'",
        which_fn=which_fn,
        run_fn=run_fn,
    )
    changed = {ln.strip() for ln in diff_stdout.splitlines() if ln.strip()}
    changed.update(_ls_untracked(repo_root, pathspecs, which_fn=which_fn, run_fn=run_fn))
    return changed


def run_gh_command(
    args: Sequence[str],
    *,
    timeout_s: float | None = None,
    error_context: str = "gh command failed",
    which_fn: Callable[[str], str | None] = shutil.which,
    run_fn: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> str:
    """Invoke `gh <args...>` with fail-fast error handling and return stdout."""
    return _run_cli(
        "gh",
        args,
        timeout_s=timeout_s,
        error_context=error_context,
        which_fn=which_fn,
        run_fn=run_fn,
    )


def print_error_list(header: str, errors: Sequence[str]) -> int:
    """Print `header` and bulleted `errors` to stderr and return exit code 1."""
    print(header, file=sys.stderr)
    for err in errors:
        print(f"  - {err}", file=sys.stderr)
    return 1


def write_json_output(payload: object, out_path: Path | None = None) -> None:
    """Serialize `payload` as formatted JSON to `out_path` or stdout."""
    encoded = json.dumps(payload, indent=2) + "\n"
    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(encoded, encoding="utf-8")
    else:
        print(encoded, end="")
