"""Orchestrate git diffs, shard scoping, freshness checks, and `ReviewPlan` compilation.

Purpose:
  Assemble complete or `--changed-since`-scoped chapter and `--code` review plans,
  pre-generate unified diff patches under `.cache/review-diff/`, and validate
  `docs/CHAPTER_INDEX.md` freshness before Pass-3 clean-room execution.

Usage:
  from lib.review_plan.planner import build_review_plan

Invariants:
  - Pure stdlib-only with zero PyYAML or third-party dependencies.
"""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from pathlib import Path

from lib import chapter_index
from lib.enums import RubricKey
from lib.markdown import VUE_TAG_RE
from lib.paths import ROOT_DIR, relativize_path, resolve_root
from lib.review_plan.models import (
    DEFAULT_OVERLAP_LINES,
    DEFAULT_TARGET_LINES,
    DIFF_CONTEXT_LINES,
    HEADER_CONTEXT_LINES,
    MAX_LEDGER_ITEMS,
    STRUCTURAL_EDIT_RE,
    ChapterPlanBundle,
    DiffChangeSummary,
    ReviewPlan,
    ShardSpec,
    SubagentTask,
)
from lib.review_plan.prompts import (
    load_chapter_book_context,
    render_code_shard_tasks,
    render_diff_guardian_task,
    render_macro_task,
    render_shard_task,
    render_visual_task,
    resolve_visual_slug,
    visual_cache_status,
)
from lib.review_plan.sharding import (
    build_prior_ledger,
    build_shards,
    collect_code_units,
    discover_code_context_files,
    find_scope_anchor_end,
    pack_units_into_ranges,
)
from lib.vcs import git_changed_files, git_untracked_files, parse_hunk_new_span, run_git


def _format_untracked_patch(resolved_root: Path, rel_path: str) -> str:
    """Render a synthetic unified diff hunk (`--- /dev/null`) for an untracked file."""
    target = resolved_root / rel_path
    if not target.is_file():
        return ""
    content = target.read_text(encoding="utf-8", errors="replace").splitlines()
    header = [
        f"diff --git a/{rel_path} b/{rel_path}",
        "new file mode 100644",
        "--- /dev/null",
        f"+++ b/{rel_path}",
        f"@@ -0,0 +1,{len(content)} @@",
    ]
    return "\n".join([*header, *(f"+{ln}" for ln in content)]) + "\n"


def _write_diff_patch(
    resolved_root: Path,
    chapter_rel: str | None,
    slug: str,
    base_ref: str,
    code_rels: list[str] | None = None,
    *,
    run_fn: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> str:
    """Write unified diff (tracked + untracked files) since `base_ref` under `.cache/review-diff/`."""
    effective_run = run_fn or subprocess.run
    diff_rel = f".cache/review-diff/{slug}.patch"
    diff_path = resolved_root / diff_rel
    diff_path.parent.mkdir(parents=True, exist_ok=True)
    if not (resolved_root / ".git").exists():
        diff_path.write_text(
            f"# No .git directory under {resolved_root.name}; base_ref={base_ref}\n",
            encoding="utf-8",
        )
        return diff_rel
    pathspecs: list[str] = []
    if chapter_rel:
        pathspecs.extend([chapter_rel, "book/.vitepress/theme/"])
    for crel in code_rels or []:
        if crel not in pathspecs:
            pathspecs.append(crel)
    diff_stdout = run_git(
        resolved_root,
        "diff",
        f"-U{DIFF_CONTEXT_LINES}",
        base_ref,
        "--",
        *pathspecs,
        error_context=f"git diff failed for base_ref '{base_ref}'",
        run_fn=effective_run,
    )
    untracked = git_untracked_files(resolved_root, pathspecs, run_fn=effective_run)
    extra_patches = [_format_untracked_patch(resolved_root, rel) for rel in sorted(untracked)]
    combined = diff_stdout + "".join(extra_patches)
    body = combined if combined.strip() else f"# Empty diff against {base_ref} for {', '.join(pathspecs)}\n"
    diff_path.write_text(body, encoding="utf-8")
    return diff_rel


def _check_chapter_index_freshness(resolved_root: Path, allow_stale: bool) -> None:
    """Fail fast when `docs/CHAPTER_INDEX.md` is missing or stale relative to repo chapters."""
    if allow_stale:
        return
    idx_path = resolved_root / "docs" / "CHAPTER_INDEX.md"
    if not idx_path.is_file() and not (resolved_root / "roadmap.yaml").is_file():
        return
    expected = chapter_index.render_chapter_index_md(resolved_root)
    if not idx_path.is_file() or idx_path.read_text(encoding="utf-8") != expected:
        raise RuntimeError(
            "docs/CHAPTER_INDEX.md is missing or stale; run 'python3 scripts/build.py' before building review plan"
        )


def _git_diff_summary(
    resolved_root: Path,
    since_ref: str,
    rel_path: str,
    *,
    run_fn: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> DiffChangeSummary:
    """Compute touched line numbers and structural/visual flags for `rel_path` since `since_ref`."""
    if not (resolved_root / ".git").exists():
        return DiffChangeSummary(set(), False, False)
    effective_run = run_fn or subprocess.run
    if git_untracked_files(resolved_root, [rel_path], run_fn=effective_run):
        lines = (resolved_root / rel_path).read_text(encoding="utf-8", errors="replace").splitlines()
        return DiffChangeSummary(set(range(1, len(lines) + 1)), True, True)

    diff_stdout = run_git(
        resolved_root,
        "diff",
        "-U0",
        since_ref,
        "--",
        rel_path,
        error_context=f"git diff failed for changed_since '{since_ref}'",
        run_fn=effective_run,
    )
    touched: set[int] = set()
    structural = False
    visual = False
    for raw in diff_stdout.splitlines():
        if span := parse_hunk_new_span(raw):
            start, cnt = span
            if cnt == 0:
                touched.add(max(1, start))
            else:
                touched.update(range(start, start + cnt))
        elif raw.startswith(("+", "-")) and not raw.startswith(("+++", "---")):
            body = raw[1:].strip()
            if STRUCTURAL_EDIT_RE.search(body):
                structural = True
            if VUE_TAG_RE.match(body) or body == "$$" or "mermaid" in body.lower():
                visual = True
    return DiffChangeSummary(touched, structural, visual)


def _select_scoped_chapter_shards(
    shards: list[ShardSpec], summary: DiffChangeSummary, overlap_lines: int
) -> tuple[list[int], bool]:
    """Return `(selected_shard_indices, run_macro)` based on `DiffChangeSummary`."""
    if not summary.touched_lines:
        return [], False
    direct: list[int] = []
    for sh in shards:
        lo = max(1, sh.start_line - overlap_lines)
        hi = sh.end_line + overlap_lines
        if any(lo <= ln <= hi for ln in summary.touched_lines):
            direct.append(sh.index)
    if summary.structural_change and direct:
        min_idx = min(direct)
        return [sh.index for sh in shards if sh.index >= min_idx], True
    return direct, False


class ScopedChapterSelection:
    """Scoped chapter shard indices and macro/visual critic enable flags."""

    def __init__(self, selected: list[int], run_macro: bool, run_visual: bool) -> None:
        """Store selected shard numbers alongside macro and visual execution flags."""
        self.selected = selected
        self.run_macro = run_macro
        self.run_visual = run_visual


def _scope_chapter_shards(
    shards: list[ShardSpec],
    resolved_root: Path,
    changed_since: str,
    chapter_rel: str,
    overlap_lines: int,
    scope_reasons: list[str],
    run_fn: Callable[..., subprocess.CompletedProcess[str]],
) -> ScopedChapterSelection:
    """Narrow shard indices and macro/visual flags from git changes since `changed_since`."""
    summary = _git_diff_summary(resolved_root, changed_since, chapter_rel, run_fn=run_fn)
    selected, run_macro = _select_scoped_chapter_shards(shards, summary, overlap_lines)
    seam_vues = sorted({w.split("-> ", 1)[1] for s in shards for w in s.widgets if "<unresolved:" not in w})
    seam_slices = sorted({sl.split(": ", 1)[1].split("#", 1)[0] for s in shards for sl in s.transclusions})
    changed_seams = git_changed_files(resolved_root, changed_since, [*seam_vues, *seam_slices], run_fn=run_fn)
    for s in shards:
        s_files = {w.split("-> ", 1)[1] for w in s.widgets if "-> " in w} | {
            sl.split(": ", 1)[1].split("#", 1)[0] for sl in s.transclusions
        }
        if s.index not in selected and (s_files & changed_seams):
            selected.append(s.index)
    selected.sort()
    theme_changed = bool(
        git_changed_files(resolved_root, changed_since, ["book/.vitepress/theme/"], run_fn=run_fn)
    )
    run_visual = summary.visual_change or theme_changed or bool(set(seam_vues) & changed_seams)
    scope_reasons.append(
        f"shards={selected}" + (" +macro(structural)" if run_macro else "") + (" +visual" if run_visual else "")
    )
    return ScopedChapterSelection(selected=selected, run_macro=run_macro, run_visual=run_visual)


def _build_chapter_tasks(
    chapter_path: Path,
    resolved_root: Path,
    target_lines: int,
    overlap_lines: int,
    changed_since: str | None,
    allow_stale_index: bool,
    scope_reasons: list[str],
    max_ledger_items: int,
    run_fn: Callable[..., subprocess.CompletedProcess[str]],
) -> ChapterPlanBundle:
    """Build chapter shards, PriorLedgers, continuity context, and frozen textbook subagent tasks."""
    resolved_chap = (chapter_path if chapter_path.is_absolute() else (resolved_root / chapter_path)).resolve()
    if not resolved_chap.is_file():
        raise FileNotFoundError(f"Chapter file not found: '{chapter_path}'")
    _check_chapter_index_freshness(resolved_root, allow_stale_index)
    chapter_rel = relativize_path(resolved_chap, resolved_root).as_posix()
    lines = resolved_chap.read_text(encoding="utf-8").splitlines()
    total_lines = len(lines)
    shards = build_shards(resolved_chap, resolved_root, lines, target_lines, overlap_lines)
    book_ctx = load_chapter_book_context(resolved_root, chapter_rel)

    selected = [s.index for s in shards]
    run_macro, run_visual = True, True
    if changed_since:
        scoped = _scope_chapter_shards(
            shards, resolved_root, changed_since, chapter_rel, overlap_lines, scope_reasons, run_fn
        )
        selected, run_macro, run_visual = scoped.selected, scoped.run_macro, scoped.run_visual

    tasks: list[SubagentTask] = []
    scope_end = find_scope_anchor_end(lines)
    for sh in shards:
        if sh.index not in selected:
            continue
        ledger = build_prior_ledger(lines, sh.start_line, max_items=max_ledger_items)
        vue_files = [w.split("-> ", 1)[1] for w in sh.widgets if "<unresolved:" not in w]
        slice_files = sorted({s.split(": ", 1)[1] for s in sh.transclusions})
        anchor_end = min(scope_end, sh.start_line - 1) if sh.index > 1 and scope_end > 0 else 0
        tasks.append(render_shard_task("Cold-Reader", RubricKey.COLD_READER, chapter_rel, sh, ledger, [*vue_files, *slice_files], anchor_end, book_ctx))
        tasks.append(render_shard_task("Math & Logic Editor", RubricKey.MATH_EDITOR, chapter_rel, sh, ledger, slice_files, anchor_end, book_ctx))
    if run_macro:
        tasks.append(render_macro_task(chapter_rel, total_lines, book_ctx))
    if run_visual:
        visual_slug = resolve_visual_slug(resolved_chap)
        cache_status = visual_cache_status(resolved_root, resolved_chap, visual_slug)
        tasks.append(render_visual_task(chapter_rel, visual_slug, cache_status, total_lines, [w for s in shards for w in s.widgets], book_ctx))
    return ChapterPlanBundle(chapter_rel, resolved_chap.stem, total_lines, shards, tasks)


def _build_code_tasks(
    code_paths: list[Path],
    resolved_root: Path,
    target_lines: int,
    changed_since: str | None,
    scope_reasons: list[str],
    run_fn: Callable[..., subprocess.CompletedProcess[str]],
) -> tuple[list[str], list[SubagentTask]]:
    """Build sharded frozen-prompt architecture and clarity tasks for `--code` files."""
    code_rels: list[str] = []
    seen_rels: set[str] = set()
    tasks: list[SubagentTask] = []
    for cpath in code_paths:
        resolved_code = (cpath if cpath.is_absolute() else (resolved_root / cpath)).resolve()
        if not resolved_code.is_file():
            raise FileNotFoundError(f"Code file not found: '{cpath}'")
        crel = relativize_path(resolved_code, resolved_root).as_posix()
        if crel in seen_rels:
            continue
        seen_rels.add(crel)
        code_rels.append(crel)
        c_lines = resolved_code.read_text(encoding="utf-8").splitlines()
        c_units = collect_code_units(resolved_code, c_lines, target_lines)
        c_packed = pack_units_into_ranges(c_units, target_lines)
        c_diff = _git_diff_summary(resolved_root, changed_since, crel, run_fn=run_fn) if changed_since else None
        header_end = min(HEADER_CONTEXT_LINES, max(0, (c_units[1].start_line - 1) if len(c_units) > 1 else 0))
        ctx_files = discover_code_context_files(resolved_root, resolved_code)
        for cidx, cspan in enumerate(c_packed, start=1):
            if c_diff is not None and not any(cspan.start_line <= ln <= cspan.end_line for ln in c_diff.touched_lines):
                continue
            tasks.extend(render_code_shard_tasks(crel, cspan, cidx, len(c_packed), header_end, ctx_files))
            if changed_since:
                scope_reasons.append(f"code:{crel}#S{cidx}")
    return code_rels, tasks


def build_review_plan(
    chapter_path: Path | None = None,
    *,
    code_paths: list[Path] | None = None,
    root_dir: Path | None = None,
    target_lines: int = DEFAULT_TARGET_LINES,
    overlap_lines: int = DEFAULT_OVERLAP_LINES,
    base_ref: str | None = None,
    changed_since: str | None = None,
    allow_stale_index: bool = False,
    max_ledger_items: int = MAX_LEDGER_ITEMS,
    run_fn: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> ReviewPlan:
    """Build a complete overlapping-shard, code, global, and regression `ReviewPlan`."""
    if chapter_path is None and not code_paths:
        raise ValueError("Provide --chapter and/or --code target files.")
    if target_lines <= 0:
        raise ValueError(f"--target-lines must be positive, got {target_lines}")
    if overlap_lines < 0:
        raise ValueError(f"--overlap-lines must be non-negative, got {overlap_lines}")
    effective_run = run_fn or subprocess.run
    resolved_root = resolve_root(root_dir, ROOT_DIR)
    tasks: list[SubagentTask] = []
    shards: list[ShardSpec] = []
    chapter_rel: str | None = None
    total_lines = 0
    slug = "code_bundle"
    scope_reasons: list[str] = []

    if chapter_path is not None:
        bundle = _build_chapter_tasks(
            chapter_path,
            resolved_root,
            target_lines,
            overlap_lines,
            changed_since,
            allow_stale_index,
            scope_reasons,
            max_ledger_items,
            effective_run,
        )
        chapter_rel, slug, total_lines, shards = (
            bundle.chapter_rel,
            bundle.slug,
            bundle.total_lines,
            bundle.shards,
        )
        tasks.extend(bundle.tasks)

    code_rels, code_tasks = _build_code_tasks(
        code_paths or [], resolved_root, target_lines, changed_since, scope_reasons, effective_run
    )
    tasks.extend(code_tasks)
    if chapter_path is None and code_paths:
        slug = f"code_{code_paths[0].stem}"

    if base_ref:
        diff_rel = _write_diff_patch(resolved_root, chapter_rel, slug, base_ref, code_rels, run_fn=effective_run)
        label = chapter_rel or ", ".join(code_rels)
        extras = [*([chapter_rel] if chapter_rel else []), *code_rels]
        tasks.append(render_diff_guardian_task(label, base_ref, diff_rel, extras))

    scope_note = (
        f"SCOPED (since {changed_since}: {', '.join(scope_reasons) or 'diff-only'})"
        if changed_since
        else "FULL SWEEP"
    )
    return ReviewPlan(
        chapter=chapter_rel,
        slug=slug,
        total_lines=total_lines,
        base_ref=base_ref,
        changed_since=changed_since,
        scope_note=scope_note,
        code_files=code_rels,
        shards=shards,
        tasks=tasks,
    )
