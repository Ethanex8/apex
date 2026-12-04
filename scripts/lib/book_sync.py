"""Synchronize textbook transclusions, anchored `#L...` links, badges, and git prose impact.

Purpose:
  Keep `systems/*/chapters/*.md` line fragments (`#L<start>-L<end>`), visible link labels
  (`line N` / `lines A–B`), and file line-count badges synchronized with live source code
  via `lib.anchors`, and detect chapter sections impacted by code edits relative to git refs.

Usage:
  from lib.book_sync import detect_prose_impact, sync_all_chapters, sync_chapter_text

Invariants:
  - Pure stdlib-only with zero PyYAML or third-party dependencies.
  - Ignores fenced code blocks, display math blocks, and inline backtick spans.
"""

from __future__ import annotations

import functools
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from lib.anchors import AnchorError, resolve_anchor
from lib.markdown import update_fence_state
from lib.paths import ROOT_DIR, discover_chapter_files, relativize_path, resolve_root
from lib.paths import resolve_repo_target as resolve_target_file
from lib.vcs import parse_hunk_new_span, run_git

SYNC_DIRECTIVE_RE = re.compile(r"^<!--\s*book-sync:\s*(.+?)\s*-->$")
TRANSCLUDE_RE = re.compile(
    r"^(<<<\s+)(@/[^\s{#\[]+|\.\.?/[^\s{#\[]+)(?:#L\d+(?:-L?\d+)?)?(.*)$"
)
MD_LINK_RE = re.compile(r'\[([^\]]+)\]\(([^)\s"]+)(?:\s+"([^"]*)")?\)')
LINE_BADGE_RE = re.compile(r"^(\s*\(`?)([\d,]+)(`?\s+lines?\))")
LABEL_LINES_RE = re.compile(r"\blines?\s+\d+(?:\s*([–-])\s*\d+)?\b")
LINE_FRAG_RE = re.compile(r"^L(\d+)(?:-L?(\d+))?$")


@dataclass
class LinkRewrite:
    """Single Markdown link/badge match and replacement within one chapter line."""

    start: int
    end: int
    replacement: str


def parse_anchor_title(title: str | None) -> str | None:
    """Extract explicit `<spec>` from a Markdown link title `'anchor: <spec>'`, or return None."""
    if not title:
        return None
    stripped = title.strip()
    if stripped.startswith("anchor:"):
        return stripped[len("anchor:") :].strip()
    return None


def format_line_fragment(start_ln: int, end_ln: int) -> str:
    """Format a 1-indexed line range as `#L<n>` or `#L<s>-L<e>`."""
    return f"#L{start_ln}" if start_ln == end_ln else f"#L{start_ln}-L{end_ln}"


def _format_label_match(start_ln: int, end_ln: int, match: re.Match[str]) -> str:
    """Format a single `line N` / `lines A–B` substring while preserving separator char."""
    dash = match.group(1) or "–"
    return f"line {start_ln}" if start_ln == end_ln else f"lines {start_ln}{dash}{end_ln}"


def format_label_lines(label: str, start_ln: int, end_ln: int) -> str:
    """Update `line N` or `lines A–B` inside a Markdown link's visible label text."""
    return LABEL_LINES_RE.sub(
        functools.partial(_format_label_match, start_ln, end_ln), label
    )


def infer_implicit_symbol(label: str) -> str | None:
    """Extract an implicit code symbol from a backticked link label like `` `Oracle.step()` ``."""
    stripped = label.strip()
    if not (stripped.startswith("`") and stripped.endswith("`")):
        return None
    inner = re.sub(r"\([^)]*\)$", "", stripped[1:-1].strip())
    if re.match(r"^[A-Za-z_][A-Za-z0-9_.]*$", inner):
        return inner
    return None


def is_inside_outer_backticks(line: str, pos: int) -> bool:
    """Return True if character offset `pos` falls inside an active inline code span."""
    fence_len = 0
    i = 0
    while i < pos:
        if line[i] == "\\" and fence_len == 0:
            i += 2
            continue
        if line[i] == "`":
            j = i
            while j < len(line) and line[j] == "`":
                j += 1
            run = j - i
            if fence_len == 0:
                fence_len = run
            elif run == fence_len:
                fence_len = 0
            i = j
            continue
        i += 1
    return fence_len > 0


def _resolve_fragment_and_label(
    label: str,
    href: str,
    file_part: str,
    frag: str,
    target_path: Path,
    anchor_spec: str | None,
    has_line_badge: bool,
    rel_chap: Path,
    line_num: int,
    errors: list[str],
) -> tuple[str, str]:
    """Resolve `#L...` fragments or symbol links via `anchor_spec`, returning `(new_label, new_href)`."""
    if not target_path.is_file():
        return label, href
    is_line_frag = bool(frag and LINE_FRAG_RE.match(frag))
    spec = anchor_spec or infer_implicit_symbol(label)
    if is_line_frag and spec is not None:
        try:
            s_ln, e_ln = resolve_anchor(target_path, spec)
        except AnchorError as exc:
            errors.append(f"[{rel_chap}:{line_num}] {exc}")
            return label, href
        return format_label_lines(label, s_ln, e_ln), f"{file_part}{format_line_fragment(s_ln, e_ln)}"
    if not frag and not has_line_badge and spec is not None and spec not in {target_path.name, target_path.stem}:
        try:
            s_ln, e_ln = resolve_anchor(target_path, spec)
        except AnchorError as exc:
            if anchor_spec is not None:
                errors.append(f"[{rel_chap}:{line_num}] {exc}")
            return label, href
        return label, f"{file_part}{format_line_fragment(s_ln, e_ln)}"
    return label, href


def _resolve_link_rewrite(
    match: re.Match[str],
    line: str,
    chap_path: Path,
    root_dir: Path,
    rel_chap: Path,
    line_num: int,
    line_count_cache: dict[Path, int],
    errors: list[str],
) -> LinkRewrite | None:
    """Compute a `LinkRewrite` for one relative code link or line-count badge, if changed."""
    label, href, title = match.groups()
    if href.startswith(("http://", "https://", "mailto:", "#", "/")):
        return None
    file_part, _, frag = href.partition("#")
    target_path = resolve_target_file(chap_path.parent, root_dir, file_part)
    if target_path is None:
        errors.append(f"[{rel_chap}:{line_num}] Path escapes repository root: '{href}'")
        return None
    if not target_path.exists():
        return None

    anchor_spec = parse_anchor_title(title)
    has_line_badge = bool(not frag and target_path.is_file() and LINE_BADGE_RE.match(line[match.end() :]))
    new_label, new_href = _resolve_fragment_and_label(
        label, href, file_part, frag, target_path, anchor_spec, has_line_badge, rel_chap, line_num, errors
    )

    title_part = f' "{title}"' if title is not None else ""
    new_link = f"[{new_label}]({new_href}{title_part})"
    end_pos = match.end()

    if has_line_badge and (badge_m := LINE_BADGE_RE.match(line[end_pos:])):
        if target_path not in line_count_cache:
            line_count_cache[target_path] = len(target_path.read_text(encoding="utf-8").splitlines())
        prefix, _, suffix = badge_m.groups()
        new_link += f"{prefix}{line_count_cache[target_path]:,}{suffix}"
        end_pos += badge_m.end()

    if new_link == line[match.start() : end_pos]:
        return None
    return LinkRewrite(match.start(), end_pos, new_link)


def _rewrite_line_links(
    line: str,
    chap_path: Path,
    root_dir: Path,
    rel_chap: Path,
    line_num: int,
    line_count_cache: dict[Path, int],
    errors: list[str],
) -> str:
    """Rewrite anchored `#L...` code links and file line-count badges on one Markdown line."""
    rewrites: list[LinkRewrite] = []
    for match in MD_LINK_RE.finditer(line):
        if is_inside_outer_backticks(line, match.start()):
            continue
        rw = _resolve_link_rewrite(
            match, line, chap_path, root_dir, rel_chap, line_num, line_count_cache, errors
        )
        if rw is not None:
            rewrites.append(rw)

    if not rewrites:
        return line
    out = line
    for rw in reversed(rewrites):
        out = out[: rw.start] + rw.replacement + out[rw.end :]
    return out


def _sync_transclusion_line(
    line: str,
    tr_match: re.Match[str],
    resolved_chap: Path,
    resolved_root: Path,
    rel_chap: Path,
    idx: int,
    pending_anchor: tuple[int, str] | None,
    errors: list[str],
) -> str:
    """Resolve `<<<` transclusion against `pending_anchor` and return updated line."""
    if pending_anchor is None:
        return line
    prefix, raw_target, suffix = tr_match.groups()
    target_path = resolve_target_file(resolved_chap.parent, resolved_root, raw_target)
    _, spec = pending_anchor
    if target_path is None:
        errors.append(f"[{rel_chap}:{idx}] Transclusion escapes repository root: '{raw_target}'")
        return line
    if not target_path.is_file():
        errors.append(f"[{rel_chap}:{idx}] Transcluded file does not exist: '{raw_target}'")
        return line
    try:
        s_ln, e_ln = resolve_anchor(target_path, spec)
    except AnchorError as exc:
        errors.append(f"[{rel_chap}:{idx}] {exc}")
        return line
    indent = line[: len(line) - len(line.lstrip())]
    return f"{indent}{prefix}{raw_target}{format_line_fragment(s_ln, e_ln)}{suffix}"


def sync_chapter_text(chap_path: Path, root_dir: Path | None = None) -> tuple[str, list[str]]:
    """Return `(synced_text, errors)` for one textbook chapter without writing to disk."""
    resolved_root = resolve_root(root_dir, ROOT_DIR)
    resolved_chap = chap_path.resolve()
    rel_chap = relativize_path(resolved_chap, resolved_root)
    raw_text = resolved_chap.read_text(encoding="utf-8")
    lines = raw_text.splitlines()
    errors: list[str] = []
    line_count_cache: dict[Path, int] = {}
    out_lines: list[str] = []
    active_fence: tuple[str, int] | None = None
    in_math = False
    pending_anchor: tuple[int, str] | None = None

    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        active_fence, toggled = update_fence_state(stripped, active_fence)
        if toggled or active_fence is not None:
            if toggled:
                pending_anchor = None
            out_lines.append(line)
            continue
        if stripped == "$$":
            in_math = not in_math
            out_lines.append(line)
            continue
        if dir_m := SYNC_DIRECTIVE_RE.match(stripped):
            pending_anchor = (idx, dir_m.group(1))
            out_lines.append(line)
            continue
        if tr_m := TRANSCLUDE_RE.match(stripped):
            out_lines.append(
                _sync_transclusion_line(
                    line, tr_m, resolved_chap, resolved_root, rel_chap, idx, pending_anchor, errors
                )
            )
            pending_anchor = None
            continue
        if pending_anchor is not None and stripped:
            pending_anchor = None
        if in_math:
            out_lines.append(line)
            continue
        out_lines.append(
            _rewrite_line_links(line, resolved_chap, resolved_root, rel_chap, idx, line_count_cache, errors)
        )

    return "\n".join(out_lines) + ("\n" if raw_text.endswith("\n") else ""), errors


def sync_all_chapters(
    root_dir: Path | None = None, check_only: bool = False
) -> tuple[list[Path], list[str]]:
    """Sync every `systems/*/chapters/*.md`, returning `(changed_paths, errors)`."""
    resolved_root = resolve_root(root_dir, ROOT_DIR)
    changed: list[Path] = []
    all_errors: list[str] = []
    for chap_path in discover_chapter_files(resolved_root):
        orig = chap_path.read_text(encoding="utf-8")
        synced, errs = sync_chapter_text(chap_path, resolved_root)
        all_errors.extend(errs)
        if synced != orig:
            changed.append(chap_path)
            if not check_only:
                chap_path.write_text(synced, encoding="utf-8")
    return changed, all_errors


def _collect_git_changed_ranges(root_dir: Path, base_ref: str) -> dict[Path, list[tuple[int, int]]]:
    """Return modified new-file line ranges per `systems/` file vs. `base_ref`."""
    resolved_root = root_dir.resolve()
    diff_stdout = run_git(
        resolved_root,
        "diff",
        "--unified=0",
        base_ref,
        "--",
        "systems/",
        error_context=f"git diff against '{base_ref}' failed",
        run_fn=subprocess.run,
    )

    ranges: dict[Path, list[tuple[int, int]]] = {}
    current_file: Path | None = None
    for raw in diff_stdout.splitlines():
        if raw.startswith("+++ b/"):
            current_file = (resolved_root / raw[6:]).resolve()
            ranges.setdefault(current_file, [])
        elif raw == "+++ /dev/null":
            current_file = None
        elif current_file is not None and (span := parse_hunk_new_span(raw)):
            start, count = span
            end = start if count == 0 else start + count - 1
            ranges[current_file].append((start, end))
    return ranges


def detect_prose_impact(base_ref: str, root_dir: Path | None = None) -> list[str]:
    """Identify chapter sections whose transcluded code lines changed relative to `base_ref`."""
    resolved_root = resolve_root(root_dir, ROOT_DIR)
    diff_ranges = _collect_git_changed_ranges(resolved_root, base_ref)
    impacts: list[str] = []

    for chap_path in discover_chapter_files(resolved_root):
        rel_chap = relativize_path(chap_path, resolved_root)
        lines = chap_path.read_text(encoding="utf-8").splitlines()
        heading = "(Top of chapter)"
        pending_spec: str | None = None
        active_fence: tuple[str, int] | None = None

        for idx, line in enumerate(lines, start=1):
            stripped = line.strip()
            active_fence, toggled = update_fence_state(stripped, active_fence)
            if toggled or active_fence is not None:
                pending_spec = None
                continue
            if stripped.startswith("#"):
                heading = stripped.lstrip("#").strip()
            if dir_m := SYNC_DIRECTIVE_RE.match(stripped):
                pending_spec = dir_m.group(1)
                continue
            if (tr_m := TRANSCLUDE_RE.match(stripped)) and pending_spec is not None:
                target = resolve_target_file(chap_path.parent, resolved_root, tr_m.group(2))
                hunks = diff_ranges.get(target) if target is not None else None
                if hunks and target is not None and target.is_file():
                    try:
                        s_ln, e_ln = resolve_anchor(target, pending_spec)
                    except AnchorError:
                        pending_spec = None
                        continue
                    if any(not (h_end < s_ln or h_start > e_ln) for h_start, h_end in hunks):
                        rel_target = relativize_path(target, resolved_root)
                        impacts.append(
                            f"{rel_chap}:{idx} [{heading}] -> {rel_target}"
                            f"{format_line_fragment(s_ln, e_ln)} ({pending_spec})"
                        )
                pending_spec = None
            elif stripped:
                pending_spec = None
    return impacts
