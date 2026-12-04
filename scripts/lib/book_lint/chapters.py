"""Whole-chapter line scanner, frontmatter validator, and multi-chapter entry point.

Purpose:
  Orchestrate `sync_book` drift checks, directive/fence/math/transclusion state
  transitions, prose validation, and front-matter HR hygiene across chapters.

Usage:
  from lib.book_lint.chapters import validate_chapters

Invariants:
  - Pure stdlib-only with zero PyYAML or third-party dependencies.
"""

from __future__ import annotations

from pathlib import Path

from lib.book_lint.blocks import (
    flush_unused_anchor,
    flush_unused_gates,
    handle_fence_transition,
    validate_chapter_details,
    validate_no_double_hr,
    validate_transclusion,
)
from lib.book_lint.config import (
    BOOK_GATE_RE,
    DEFAULT_PROSE_NON_CODE_TERMS,
    LEGACY_EXPECT_RE,
    TEMPLATE_HEADER_SCAN_LINES,
    TEMPLATE_V1_RE,
    ChapterScanState,
    ChapterValidationResult,
    append_unique,
    load_chapter_packs,
    load_notation_config,
)
from lib.book_lint.prose import check_heading_opening, validate_prose_line, validate_template_and_budget
from lib.book_sync import SYNC_DIRECTIVE_RE, sync_chapter_text
from lib.enums import BookGate
from lib.markdown import update_fence_state
from lib.paths import ROOT_DIR, discover_chapter_files, relativize_path, resolve_root


def _load_checked_chapter_text(
    resolved_chap: Path, resolved_root: Path, rel_chap: Path, errors: list[str]
) -> str:
    """Read chapter text and record any `sync_book` drift errors."""
    orig_text = resolved_chap.read_text(encoding="utf-8")
    synced_text, sync_errs = sync_chapter_text(resolved_chap, resolved_root)
    for err in sync_errs:
        append_unique(errors, err)
    if not sync_errs and synced_text != orig_text:
        append_unique(
            errors,
            f"[{rel_chap}] Line references or badge out of sync (run 'python3 scripts/sync_book.py')",
        )
    return orig_text


def _process_chapter_directive(
    rel_chap: Path,
    idx: int,
    stripped: str,
    state: ChapterScanState,
    errors: list[str],
) -> bool:
    """Handle `book-gate`, legacy `expect-symbol`, and `book-sync` HTML directives; return True if consumed."""
    if gate_m := BOOK_GATE_RE.match(stripped):
        gate_kind = gate_m.group(1)
        reason = gate_m.group(2).strip()
        if not reason:
            append_unique(errors, f"[{rel_chap}:{idx}] Empty reason inside book-gate directive")
        else:
            if gate_kind in state.pending_gates:
                prev_ln, _ = state.pending_gates[gate_kind]
                append_unique(
                    errors,
                    f"[{rel_chap}:{prev_ln}] Unused '{gate_kind}' directive superseded before taking effect",
                )
            state.pending_gates[gate_kind] = (idx, reason)
        return True
    if LEGACY_EXPECT_RE.match(stripped):
        append_unique(
            errors,
            f"[{rel_chap}:{idx}] Legacy '<!-- expect-symbol: ... -->' must be upgraded to '<!-- book-sync: <anchor> -->'",
        )
        return True
    if dir_m := SYNC_DIRECTIVE_RE.match(stripped):
        flush_unused_anchor(rel_chap, state.pending_anchor, errors)
        flush_unused_gates(rel_chap, state.pending_gates, keep_slice=True, errors=errors)
        state.pending_anchor = (idx, dir_m.group(1))
        return True
    return False


def _finalize_chapter_scan(
    lines: list[str],
    rel_chap: Path,
    state: ChapterScanState,
    errors: list[str],
    warnings: list[str] | None,
    has_template_v1: bool = False,
) -> None:
    """Flush trailing directives, validate unclosed blocks, template/budgets, and forward warnings."""
    flush_unused_anchor(rel_chap, state.pending_anchor, errors)
    flush_unused_gates(rel_chap, state.pending_gates, keep_slice=False, errors=errors)
    if state.active_fence is not None:
        append_unique(errors, f"[{rel_chap}] Unclosed fenced code block at end of file")
    if state.in_math:
        append_unique(errors, f"[{rel_chap}] Unclosed '$$' math block at end of file")
    validate_chapter_details(lines, rel_chap, errors)
    validate_no_double_hr(lines, rel_chap, errors)
    validate_template_and_budget(lines, rel_chap, errors, state.warnings, has_template_v1)
    if warnings is not None:
        for msg in state.warnings:
            append_unique(warnings, msg)


def _scan_chapter_line(
    raw_line: str,
    idx: int,
    rel_chap: Path,
    resolved_chap: Path,
    resolved_root: Path,
    state: ChapterScanState,
    file_cache: dict[Path, list[str]],
    errors: list[str],
    *,
    prose_terms: frozenset[str],
    avoid_math: tuple[str, ...],
    is_digital_hw: bool,
    has_template_v1: bool,
) -> None:
    """Validate one chapter line across fence, math, directive, transclusion, and prose states."""
    stripped = raw_line.strip()
    prev_fence = state.active_fence
    state.active_fence, toggled = update_fence_state(stripped, state.active_fence)
    if toggled:
        flush_unused_anchor(rel_chap, state.pending_anchor, errors)
        state.pending_anchor = None
        state.pending_heading = check_heading_opening(
            rel_chap, state.pending_heading, stripped, opened_fence=(prev_fence is None), errors=errors
        )
        state.fence_meta = handle_fence_transition(
            rel_chap, idx, stripped, prev_fence, state.fence_meta, state.pending_gates, errors
        )
        return
    if state.active_fence is not None and state.fence_meta is not None:
        state.fence_meta.lines.append((idx, raw_line))
        return
    if stripped == "$$":
        flush_unused_anchor(rel_chap, state.pending_anchor, errors)
        state.pending_anchor = None
        flush_unused_gates(rel_chap, state.pending_gates, keep_slice=False, errors=errors)
        state.pending_heading = check_heading_opening(rel_chap, state.pending_heading, stripped, False, errors)
        state.in_math = not state.in_math
        return
    if state.in_math:
        for alias in avoid_math:
            if alias in stripped:
                msg = f"[{rel_chap}:{idx}] Non-canonical notation '{alias}' violates docs/notation.yaml"
                append_unique(errors if has_template_v1 else state.warnings, msg)
        return
    if _process_chapter_directive(rel_chap, idx, stripped, state, errors):
        return

    allow_slice = BookGate.ALLOW_LONG_SLICE in state.pending_gates
    allow_wide = BookGate.ALLOW_WIDE_FENCE in state.pending_gates
    if validate_transclusion(
        raw_line, idx, rel_chap, resolved_chap, resolved_root, state.pending_anchor, allow_slice, allow_wide, file_cache, errors
    ):
        state.pending_heading = check_heading_opening(rel_chap, state.pending_heading, stripped, False, errors)
        state.anchor_count += 1
        state.pending_anchor = None
        state.pending_gates.pop(BookGate.ALLOW_LONG_SLICE, None)
        state.pending_gates.pop(BookGate.ALLOW_WIDE_FENCE, None)
        flush_unused_gates(rel_chap, state.pending_gates, keep_slice=False, errors=errors)
        return

    if state.pending_anchor is not None and stripped:
        flush_unused_anchor(rel_chap, state.pending_anchor, errors)
        state.pending_anchor = None
    validate_prose_line(
        raw_line, stripped, idx, rel_chap, resolved_chap, resolved_root, state, file_cache, errors,
        prose_terms=prose_terms, avoid_math=avoid_math, is_digital_hw=is_digital_hw, strict_v1=has_template_v1,
    )


def _validate_single_chapter(
    chap_path: Path,
    root_dir: Path,
    file_cache: dict[Path, list[str]],
    errors: list[str],
    warnings: list[str] | None = None,
    *,
    prose_terms: frozenset[str] = DEFAULT_PROSE_NON_CODE_TERMS,
    avoid_math: tuple[str, ...] = (),
) -> int:
    """Validate one textbook chapter file and return verified anchor count."""
    resolved_chap, resolved_root = chap_path.resolve(), root_dir.resolve()
    rel_chap = relativize_path(resolved_chap, resolved_root)
    orig_text = _load_checked_chapter_text(resolved_chap, resolved_root, rel_chap, errors)
    lines = orig_text.splitlines()
    has_template_v1 = any(TEMPLATE_V1_RE.match(ln.strip()) for ln in lines[:TEMPLATE_HEADER_SCAN_LINES])
    is_digital_hw = "digital_hw" in load_chapter_packs(resolved_root, rel_chap)
    state = ChapterScanState()

    for idx, raw_line in enumerate(lines, start=1):
        _scan_chapter_line(
            raw_line, idx, rel_chap, resolved_chap, resolved_root, state, file_cache, errors,
            prose_terms=prose_terms, avoid_math=avoid_math, is_digital_hw=is_digital_hw, has_template_v1=has_template_v1,
        )

    _finalize_chapter_scan(lines, rel_chap, state, errors, warnings, has_template_v1=has_template_v1)
    return state.anchor_count


def validate_chapters(
    root_dir: Path | None = None,
    warnings: list[str] | None = None,
) -> ChapterValidationResult:
    """Return `ChapterValidationResult` across all `systems/*/chapters/*.md` and front-matter surfaces."""
    resolved_root = resolve_root(root_dir, ROOT_DIR)
    prose_terms, avoid_math = load_notation_config(resolved_root)
    errors: list[str] = []
    file_cache: dict[Path, list[str]] = {}
    chapter_paths = discover_chapter_files(resolved_root)
    anchor_count = sum(
        _validate_single_chapter(
            chap_path,
            resolved_root,
            file_cache,
            errors,
            warnings=warnings,
            prose_terms=prose_terms,
            avoid_math=avoid_math,
        )
        for chap_path in chapter_paths
    )
    for rel_surface in (Path("VISION.md"), Path("book/index.md")):
        surface = resolved_root / rel_surface
        if surface.is_file():
            validate_no_double_hr(surface.read_text(encoding="utf-8").splitlines(), rel_surface, errors)
    return ChapterValidationResult(errors=errors, chapter_count=len(chapter_paths), anchor_count=anchor_count)
