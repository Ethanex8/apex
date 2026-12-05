"""Deterministic chapter and code sharding, seam collection, and prior-ledger extraction.

Purpose:
  Partition chapters along `##`/`###` boundaries and code files along AST/SV/C/Vue
  declarations, extract widget and `<<<` transclusion seams, and compile deduplicated
  Prior-Section Ledgers for clean-room Pass-3 subagents.

Usage:
  from lib.review_plan.sharding import build_prior_ledger, build_shards, collect_code_units

Invariants:
  - Pure stdlib-only with zero PyYAML or third-party dependencies.
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import NamedTuple

from lib.markdown import (
    H2_RE,
    H3_RE,
    INLINE_MATH_RE,
    LEDGER_BOLD_RE,
    LEDGER_CODE_SPAN_RE,
    MATH_SYMBOL_RE,
    TRANSCLUDE_SLICE_RE,
    VUE_TAG_RE,
    iter_markdown_lines,
)
from lib.paths import VUE_COMPONENTS_REL, relativize_path, resolve_repo_target
from lib.review_plan.models import (
    C_FUNC_START_RE,
    MAX_LEDGER_ITEMS,
    MAX_LEDGER_TOKEN_LEN,
    SV_BLOCK_RE,
    PriorLedger,
    SectionUnit,
    ShardSpan,
    ShardSpec,
)


def _split_oversized_h2(
    lines: list[str], span_start: int, span_end: int, h2_title: str
) -> list[SectionUnit]:
    """Split an oversized `##` section along `###` boundaries without breaking subsections."""
    h3_starts: list[tuple[int, str]] = []
    for ml in iter_markdown_lines(lines[span_start - 1 : span_end], start_line=span_start):
        if not ml.fence_toggled and not ml.in_fence and H3_RE.match(ml.stripped):
            h3_starts.append((ml.line_no, ml.stripped))

    if len(h3_starts) <= 1:
        return [SectionUnit(span_start, span_end, h2_title)]

    sub_units: list[SectionUnit] = []
    for pos, (h3_line, h3_title) in enumerate(h3_starts):
        sub_start = span_start if pos == 0 else h3_line
        sub_end = (h3_starts[pos + 1][0] - 1) if pos + 1 < len(h3_starts) else span_end
        sub_units.append(SectionUnit(sub_start, sub_end, h3_title))
    return sub_units


def collect_section_units(lines: list[str], target_lines: int) -> list[SectionUnit]:
    """Partition `lines` into `##` blocks, splitting oversized blocks at `###` headings."""
    h2_starts: list[tuple[int, str]] = []
    for ml in iter_markdown_lines(lines):
        if not ml.fence_toggled and not ml.in_fence and H2_RE.match(ml.stripped):
            h2_starts.append((ml.line_no, ml.stripped))

    if not h2_starts:
        return [SectionUnit(1, max(1, len(lines)), "(Full Chapter)")]

    units: list[SectionUnit] = []
    for pos, (h2_line, h2_title) in enumerate(h2_starts):
        span_start = 1 if pos == 0 else h2_line
        span_end = (h2_starts[pos + 1][0] - 1) if pos + 1 < len(h2_starts) else len(lines)
        if span_end - span_start + 1 <= target_lines:
            units.append(SectionUnit(span_start, span_end, h2_title))
        else:
            units.extend(_split_oversized_h2(lines, span_start, span_end, h2_title))
    return units


def find_scope_anchor_end(lines: list[str]) -> int:
    """Return the last line of the chapter's opening scope block (H1 + first `##`), or 0."""
    h2_lines: list[int] = []
    for ml in iter_markdown_lines(lines):
        if not ml.fence_toggled and not ml.in_fence and H2_RE.match(ml.stripped):
            h2_lines.append(ml.line_no)
            if len(h2_lines) == 2:
                return ml.line_no - 1
    return (h2_lines[0] - 1) if len(h2_lines) == 1 and h2_lines[0] > 1 else 0


def pack_units_into_ranges(units: list[SectionUnit], target_lines: int) -> list[ShardSpan]:
    """Greedily pack contiguous `SectionUnit` spans into shards capped near `target_lines`."""
    packed: list[ShardSpan] = []
    cur_start = units[0].start_line
    cur_end = units[0].end_line
    cur_headings = [units[0].heading]

    for unit in units[1:]:
        candidate_len = unit.end_line - cur_start + 1
        if candidate_len <= target_lines:
            cur_end = unit.end_line
            cur_headings.append(unit.heading)
        else:
            packed.append(ShardSpan(cur_start, cur_end, cur_headings))
            cur_start = unit.start_line
            cur_end = unit.end_line
            cur_headings = [unit.heading]
    packed.append(ShardSpan(cur_start, cur_end, cur_headings))
    return packed


def _index_vue_components(root_dir: Path) -> dict[str, str]:
    """Map Vue component tag names to repository-relative `.vue` file paths."""
    comp_dir = root_dir / VUE_COMPONENTS_REL
    if not comp_dir.is_dir():
        return {}
    return {
        vue_path.stem: relativize_path(vue_path, root_dir).as_posix()
        for vue_path in sorted(comp_dir.rglob("*.vue"))
    }


def _resolve_transclusion_target(chapter_path: Path, raw_target: str, root_dir: Path) -> str:
    """Resolve `@/...` or relative `<<<` slice path into a repo-relative POSIX string."""
    resolved = resolve_repo_target(chapter_path.parent, root_dir, raw_target)
    return relativize_path(resolved, root_dir).as_posix() if resolved is not None else raw_target


class ShardSeams(NamedTuple):
    """Collected Vue widget, transclusion slice, and Mermaid seams for one shard."""

    widgets: list[str]
    transclusions: list[str]
    mermaids: list[str]


def _collect_shard_seams(
    lines: list[str],
    start_line: int,
    end_line: int,
    chapter_path: Path,
    root_dir: Path,
    vue_map: dict[str, str],
) -> ShardSeams:
    """Return `ShardSeams` occurring inside `[start_line, end_line]`."""
    widgets: list[str] = []
    transclusions: list[str] = []
    mermaids: list[str] = []
    pending_mermaid_line: int | None = None
    for ml in iter_markdown_lines(lines[start_line - 1 : end_line], start_line=start_line):
        if ml.fence_toggled:
            if ml.in_fence and ml.stripped.lstrip("`~").strip().lower().startswith("mermaid"):
                pending_mermaid_line = ml.line_no
            elif not ml.in_fence and pending_mermaid_line is not None:
                mermaids.append(f"L{pending_mermaid_line}: mermaid")
                pending_mermaid_line = None
            continue
        if ml.in_fence:
            if pending_mermaid_line is not None and ml.stripped:
                mermaids.append(f"L{pending_mermaid_line}: mermaid ({ml.stripped[:60]})")
                pending_mermaid_line = None
            continue
        idx, stripped = ml.line_no, ml.stripped
        if wm := VUE_TAG_RE.match(stripped):
            tag = wm.group(1)
            rel_vue = vue_map.get(tag, f"<unresolved:{tag}.vue>")
            widgets.append(f"L{idx}: <{tag} /> -> {rel_vue}")
        if tm := TRANSCLUDE_SLICE_RE.match(stripped):
            rel_src = _resolve_transclusion_target(chapter_path, tm.group(1), root_dir)
            frag = f"#L{tm.group(2)}-L{tm.group(3)}" if tm.group(2) and tm.group(3) else ""
            transclusions.append(f"L{idx}: {rel_src}{frag}")
    return ShardSeams(widgets=widgets, transclusions=transclusions, mermaids=mermaids)


def _dedupe_capped(items: list[str], limit: int) -> tuple[list[str], int]:
    """Preserve first-seen order while deduplicating, returning `(kept, overflow_count)`."""
    seen: set[str] = set()
    unique: list[str] = []
    for item in items:
        if item in seen:
            continue
        seen.add(item)
        unique.append(item)
    return unique[:limit], max(0, len(unique) - limit)


def build_prior_ledger(
    lines: list[str], before_line: int, *, max_items: int = MAX_LEDGER_ITEMS
) -> PriorLedger:
    """Compile headings, bold terms, code tokens, and math symbols before `before_line`."""
    if before_line <= 1:
        return PriorLedger()
    headings: list[str] = []
    bold_terms: list[str] = []
    code_tokens: list[str] = []
    math_symbols: list[str] = []
    for ml in iter_markdown_lines(lines[: before_line - 1], track_math=True):
        if ml.fence_toggled or ml.in_fence or ml.math_toggled:
            continue
        stripped = ml.stripped
        if ml.in_math:
            math_symbols.extend(MATH_SYMBOL_RE.findall(stripped))
            continue
        if H2_RE.match(stripped) or H3_RE.match(stripped):
            headings.append(stripped)
            continue
        for bmatch in LEDGER_BOLD_RE.finditer(stripped):
            term = bmatch.group(1).strip().rstrip(":")
            if term and not term.startswith(("Note", "Solution")):
                bold_terms.append(term)
        for cmatch in LEDGER_CODE_SPAN_RE.finditer(stripped):
            tok = cmatch.group(1).strip()
            if tok and len(tok) <= MAX_LEDGER_TOKEN_LEN:
                code_tokens.append(tok)
        for mmatch in INLINE_MATH_RE.finditer(stripped):
            math_symbols.extend(MATH_SYMBOL_RE.findall(mmatch.group(0)))

    kept_bold, bold_ov = _dedupe_capped(bold_terms, max_items)
    kept_code, code_ov = _dedupe_capped(code_tokens, max_items)
    kept_math, math_ov = _dedupe_capped(math_symbols, max_items)
    return PriorLedger(
        headings=headings,
        bold_terms=kept_bold,
        code_tokens=kept_code,
        math_symbols=kept_math,
        bold_overflow=bold_ov,
        code_overflow=code_ov,
        math_overflow=math_ov,
    )


def build_shards(
    resolved_chap: Path, resolved_root: Path, lines: list[str], target_lines: int, overlap_lines: int
) -> list[ShardSpec]:
    """Pack `lines` into overlapping `ShardSpec` ranges with widget, Mermaid, and code seams."""
    total_lines = len(lines)
    vue_map = _index_vue_components(resolved_root)
    packed = pack_units_into_ranges(collect_section_units(lines, target_lines), target_lines)
    shards: list[ShardSpec] = []
    for idx, span in enumerate(packed, start=1):
        ov_prev = (max(1, span.start_line - overlap_lines), span.start_line - 1) if overlap_lines > 0 and span.start_line > 1 else None
        ov_next = (span.end_line + 1, min(total_lines, span.end_line + overlap_lines)) if overlap_lines > 0 and span.end_line < total_lines else None
        seams = _collect_shard_seams(
            lines, span.start_line, span.end_line, resolved_chap, resolved_root, vue_map
        )
        shards.append(
            ShardSpec(
                idx,
                len(packed),
                span.start_line,
                span.end_line,
                ov_prev,
                ov_next,
                span.headings,
                seams.widgets,
                seams.transclusions,
                seams.mermaids,
            )
        )
    return shards


def _collect_python_starts(lines: list[str]) -> list[tuple[int, str]]:
    """Collect 1-indexed `(start_line, name)` markers for top-level Python defs and classes."""
    try:
        tree = ast.parse("\n".join(lines))
    except SyntaxError:
        return []
    starts: list[tuple[int, str]] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            first = min([d.lineno for d in node.decorator_list] + [node.lineno])
            starts.append((first, node.name))
    return starts


def _collect_sv_starts(lines: list[str]) -> list[tuple[int, str]]:
    """Collect 1-indexed `(start_line, name)` markers for SystemVerilog modules, functions, and tasks."""
    return [(i, m.group(1)) for i, ln in enumerate(lines, start=1) if (m := SV_BLOCK_RE.match(ln))]


def _collect_c_starts(lines: list[str]) -> list[tuple[int, str]]:
    """Collect 1-indexed `(start_line, name)` markers for C/header function definitions."""
    return [(i, m.group(1)) for i, ln in enumerate(lines, start=1) if (m := C_FUNC_START_RE.match(ln.strip()))]


def _collect_vue_starts(lines: list[str]) -> list[tuple[int, str]]:
    """Collect 1-indexed `(start_line, tag)` markers for `<script>`, `<template>`, and `<style>` blocks."""
    return [
        (i, ln.strip().split(">")[0])
        for i, ln in enumerate(lines, start=1)
        if ln.lstrip().startswith(("<script", "<template", "<style"))
    ]


_CODE_UNIT_STARTERS = {
    ".py": _collect_python_starts,
    ".sv": _collect_sv_starts,
    ".v": _collect_sv_starts,
    ".c": _collect_c_starts,
    ".h": _collect_c_starts,
    ".vue": _collect_vue_starts,
}


def collect_code_units(code_path: Path, lines: list[str], target_lines: int) -> list[SectionUnit]:
    """Partition large code/RTL/C/Vue files into AST or block-aligned `SectionUnit` spans."""
    if len(lines) <= target_lines:
        return [SectionUnit(1, max(1, len(lines)), code_path.name)]
    collector = _CODE_UNIT_STARTERS.get(code_path.suffix.lower())
    starts = collector(lines) if collector is not None else []
    if len(starts) <= 1:
        step = max(1, target_lines)
        return [
            SectionUnit(s, min(len(lines), s + step - 1), f"{code_path.name}:L{s}")
            for s in range(1, len(lines) + 1, step)
        ]
    return [
        SectionUnit(
            1 if pos == 0 else s_ln,
            (starts[pos + 1][0] - 1) if pos + 1 < len(starts) else len(lines),
            label,
        )
        for pos, (s_ln, label) in enumerate(starts)
    ]


def discover_code_context_files(resolved_root: Path, code_path: Path) -> list[str]:
    """Return paired `systems/<sys>/README.md` and `tb/test_*.py` files for `code_path` if present."""
    extras: list[str] = []
    try:
        rel_parts = code_path.resolve().relative_to(resolved_root).parts
    except ValueError:
        return extras
    if len(rel_parts) >= 3 and rel_parts[0] == "systems":
        sys_dir = resolved_root / "systems" / rel_parts[1]
        readme = sys_dir / "README.md"
        if readme.is_file():
            extras.append(relativize_path(readme, resolved_root).as_posix())
        stem = code_path.stem.removeprefix("test_")
        for cand in (sys_dir / "tb" / f"test_{stem}.py", sys_dir / "sim" / f"{stem}.py"):
            if cand.is_file() and cand.resolve() != code_path.resolve():
                extras.append(relativize_path(cand, resolved_root).as_posix())
    return extras
