"""Frozen clean-room subagent prompt builders and chapter continuity loaders.

Purpose:
  Compile syllabus neighbor / prior-chapter continuity context, visual cache
  freshness states, and frozen `SubagentTask` prompts for chapter shards, macro/visual
  critics, code shards, and Diff & Flow Regression Guardians.

Usage:
  from lib.review_plan.prompts import load_chapter_book_context, render_shard_task

Invariants:
  - Pure stdlib-only with zero PyYAML or third-party dependencies.
"""

from __future__ import annotations

from pathlib import Path

from lib.enums import RubricKey
from lib.review_plan.models import (
    ISOLATION_PROHIBITION,
    PACK_RUBRIC_TEMPLATE,
    READER_IMPACT_STEP4,
    RUBRIC_PATHS,
    ChapterBookContext,
    PriorLedger,
    ShardSpan,
    ShardSpec,
    SubagentTask,
)
from lib.roadmap_parser import parse_roadmap_book_chapters


def _format_ledger_summary(ledger: PriorLedger) -> str:
    """Format a `PriorLedger` into compact context lines for a shard prompt."""
    if not ledger.headings and not ledger.bold_terms and not ledger.code_tokens and not ledger.math_symbols:
        return "Prior-Section Ledger: (none — this is Shard 1 starting at Line 1)."
    parts = ["Prior-Section Ledger (already defined before this shard):"]
    if ledger.headings:
        parts.append("  - Headings: " + " | ".join(ledger.headings))
    if ledger.bold_terms:
        tail = f" (+{ledger.bold_overflow} more)" if ledger.bold_overflow else ""
        parts.append("  - Defined terms: " + ", ".join(ledger.bold_terms) + tail)
    if ledger.code_tokens:
        tail = f" (+{ledger.code_overflow} more)" if ledger.code_overflow else ""
        parts.append("  - Code/operator tokens: " + ", ".join(f"`{t}`" for t in ledger.code_tokens) + tail)
    if ledger.math_symbols:
        tail = f" (+{ledger.math_overflow} more)" if ledger.math_overflow else ""
        parts.append("  - Math symbols/macros: " + ", ".join(f"`{m}`" for m in ledger.math_symbols) + tail)
    return "\n".join(parts)


def _extract_prior_ledger_excerpt(ledger_path: Path, prior_rels: set[str]) -> str:
    """Return `BOOK_LEDGER.md` blocks strictly for chapters preceding the current target."""
    if not ledger_path.is_file() or not prior_rels:
        return "Prior-Chapter Continuity Ledger: (none — first chapter in book)."
    blocks: list[str] = []
    keep = False
    for line in ledger_path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            keep = any(f"(`{rel}`" in line for rel in prior_rels)
        if keep:
            blocks.append(line)
    return "\n".join(blocks).strip() if blocks else "Prior-Chapter Continuity Ledger: (none authored before this chapter)."


def load_chapter_book_context(resolved_root: Path, chapter_rel: str) -> ChapterBookContext:
    """Build active domain packs, syllabus neighbors, and prior-chapter continuity context."""
    extra_docs = [
        rel
        for rel in ("docs/STYLE_DECISIONS.md", "docs/CHAPTER_TEMPLATE.md", "docs/notation.yaml", "docs/BOOK_LEDGER.md")
        if (resolved_root / rel).is_file()
    ]
    roadmap_path = resolved_root / "roadmap.yaml"
    if not roadmap_path.is_file():
        return ChapterBookContext(extra_docs=extra_docs)
    rows = parse_roadmap_book_chapters(roadmap_path)
    idx = next((i for i, r in enumerate(rows) if f"systems/{r.system}/chapters/{r.slug}.md" == chapter_rel), None)
    if idx is None:
        return ChapterBookContext(extra_docs=extra_docs)
    cur = rows[idx]
    packs = [
        PACK_RUBRIC_TEMPLATE.format(pack=pk)
        for pk in cur.review_packs
        if pk and (resolved_root / PACK_RUBRIC_TEMPLATE.format(pack=pk)).is_file()
    ]
    neighbors = [
        f"- {tag}: {r.chapter_id} *{r.title}* (`{r.system}`) — {r.summary}"
        for tag, r in (
            ("Prev", rows[idx - 1] if idx > 0 else None),
            ("Current", cur),
            ("Next", rows[idx + 1] if idx + 1 < len(rows) else None),
        )
        if r is not None
    ]
    prior_rels = {f"systems/{r.system}/chapters/{r.slug}.md" for r in rows[:idx]}
    prior_note = _extract_prior_ledger_excerpt(resolved_root / "docs" / "BOOK_LEDGER.md", prior_rels)
    return ChapterBookContext(
        pack_rubrics=packs,
        extra_docs=extra_docs,
        syllabus_note="Book Syllabus Neighbors:\n" + "\n".join(neighbors),
        prior_ledger_note=prior_note,
    )


def render_shard_task(
    role_prefix: str,
    rubric_key: str,
    chapter_rel: str,
    shard: ShardSpec,
    ledger: PriorLedger,
    extra_files: list[str],
    scope_anchor_end: int = 0,
    book_ctx: ChapterBookContext | None = None,
) -> SubagentTask:
    """Render one deterministic, content-agnostic shard audit task."""
    ctx = book_ctx or ChapterBookContext()
    rubric_rel = RUBRIC_PATHS[rubric_key]
    prev_txt = f"L{shard.overlap_prev[0]}-L{shard.overlap_prev[1]}" if shard.overlap_prev else "none"
    next_txt = f"L{shard.overlap_next[0]}-L{shard.overlap_next[1]}" if shard.overlap_next else "none"
    widget_txt = "\n".join(f"  - {w}" for w in shard.widgets) if shard.widgets else "  - (none in this shard)"
    slice_txt = "\n".join(f"  - {s}" for s in shard.transclusions) if shard.transclusions else "  - (none in this shard)"
    anchor_ref = f"{chapter_rel}#L1-L{scope_anchor_end}" if scope_anchor_end > 0 else ""
    ctx_docs = [d for d in ctx.extra_docs if d != "docs/CHAPTER_TEMPLATE.md"]
    allowed = [
        "GEMINI.md",
        "docs/CHAPTER_INDEX.md",
        *ctx_docs,
        rubric_rel,
        *ctx.pack_rubrics,
        *([anchor_ref] if anchor_ref else []),
        f"{chapter_rel}#L{shard.start_line}-L{shard.end_line}",
        *extra_files,
    ]
    read_list = ", ".join(f"`{f}`" for f in ["GEMINI.md", "docs/CHAPTER_INDEX.md", *ctx_docs, rubric_rel, *ctx.pack_rubrics])
    step1 = (
        f"1. Read {read_list}, and the read-only Chapter Scope Anchor `{anchor_ref}` before reading the chapter slice."
        if anchor_ref
        else f"1. Read {read_list} completely before reading the chapter slice."
    )
    prompt = "\n".join([
        f"You are `{role_prefix}` auditing Shard {shard.index}/{shard.total} of `{chapter_rel}`.",
        ISOLATION_PROHIBITION,
        step1,
        (
            f"2. Audit `{chapter_rel}` primary lines **L{shard.start_line}..L{shard.end_line}** "
            f"(read-only boundary context: previous overlap `{prev_txt}`, next overlap `{next_txt}`)."
        ),
        "3. Inspect every widget and code slice listed below at its exact Markdown insertion line:",
        "Widgets:\n" + widget_txt,
        "Transcluded code slices:\n" + slice_txt,
        *([ctx.prior_ledger_note] if ctx.prior_ledger_note else []),
        _format_ledger_summary(ledger),
        READER_IMPACT_STEP4,
    ])
    return SubagentTask(
        role=f"{role_prefix} (Shard {shard.index}/{shard.total})",
        type_name="research",
        rubric_path=rubric_rel,
        allowed_files=allowed,
        prompt=prompt,
    )


def render_macro_task(
    chapter_rel: str, total_lines: int, book_ctx: ChapterBookContext | None = None
) -> SubagentTask:
    """Render the dedicated whole-chapter macro architecture and continuity audit task."""
    ctx = book_ctx or ChapterBookContext()
    rubric_rel = RUBRIC_PATHS[RubricKey.MACRO_CRITIC]
    allowed = ["GEMINI.md", "docs/CHAPTER_INDEX.md", *ctx.extra_docs, rubric_rel, *ctx.pack_rubrics, chapter_rel]
    read_list = ", ".join(f"`{f}`" for f in ["GEMINI.md", "docs/CHAPTER_INDEX.md", *ctx.extra_docs, rubric_rel, *ctx.pack_rubrics])
    prompt = "\n".join([
        f"You are `Global Macro & Continuity Critic` auditing `{chapter_rel}` (`1..{total_lines}`).",
        ISOLATION_PROHIBITION,
        f"1. Read {read_list} completely.",
        (
            f"2. Check whole-chapter template completeness (`CHAPTER_TEMPLATE.md`), scope/word budget (`SD-01`), "
            f"section layering (`CHAPTER_INDEX.md`), and cross-chapter continuity (`{chapter_rel}` vs. prior chapters)."
        ),
        *([ctx.syllabus_note] if ctx.syllabus_note else []),
        *([ctx.prior_ledger_note] if ctx.prior_ledger_note else []),
        READER_IMPACT_STEP4,
    ])
    return SubagentTask(
        role="Global Macro & Dependency Critic",
        type_name="research",
        rubric_path=rubric_rel,
        allowed_files=allowed,
        prompt=prompt,
    )


def resolve_visual_slug(resolved_chap: Path) -> str:
    """Resolve `check_visuals.py`'s `<system>__<stem>` screenshot subdirectory name."""
    if resolved_chap.parent.name == "chapters" and resolved_chap.parent.parent.name:
        return f"{resolved_chap.parent.parent.name}__{resolved_chap.stem}"
    return resolved_chap.stem


def visual_cache_status(
    resolved_root: Path, resolved_chap: Path, visual_slug: str
) -> str:
    """Return freshness status (including dark PNG count) under `.cache/visual-audit/<visual_slug>/`."""
    shot_dir = resolved_root / ".cache" / "visual-audit" / visual_slug
    pngs = sorted(shot_dir.glob("*.png")) if shot_dir.is_dir() else []
    if not pngs:
        return "MISSING (run `check_visuals.py` before relying on PNGs)"
    dark_cnt = sum(1 for p in pngs if p.stem.endswith("_dark"))
    latest_png = max(p.stat().st_mtime for p in pngs)
    comp_dir = resolved_root / "book" / ".vitepress" / "theme" / "components"
    sources = [resolved_chap, *(comp_dir.rglob("*.vue") if comp_dir.is_dir() else [])]
    css_file = resolved_root / "book" / ".vitepress" / "theme" / "custom.css"
    if css_file.is_file():
        sources.append(css_file)
    if sources and max(s.stat().st_mtime for s in sources) > latest_png:
        return "STALE (chapter/widgets modified after PNG capture; re-run `check_visuals.py`)"
    return f"FRESH ({len(pngs)} PNGs, {dark_cnt} dark)"


def render_visual_task(
    chapter_rel: str,
    visual_slug: str,
    cache_status: str,
    total_lines: int,
    all_widgets: list[str],
    book_ctx: ChapterBookContext | None = None,
) -> SubagentTask:
    """Render the visual pedagogy, widget surface, CSS, and MathJax audit task."""
    ctx = book_ctx or ChapterBookContext()
    rubric_rel = RUBRIC_PATHS[RubricKey.VISUAL_CRITIC]
    shot_rel = f".cache/visual-audit/{visual_slug}/"
    vue_files = sorted({w.split("-> ", 1)[1] for w in all_widgets if "-> " in w and "<unresolved:" not in w})
    widget_txt = "\n".join(f"  - {w}" for w in all_widgets) if all_widgets else "  - (none in chapter)"
    ctx_docs = [d for d in ctx.extra_docs if d in ("docs/STYLE_DECISIONS.md", "docs/notation.yaml")]
    allowed = [
        "GEMINI.md",
        *ctx_docs,
        rubric_rel,
        *ctx.pack_rubrics,
        chapter_rel,
        "book/.vitepress/theme/custom.css",
        *vue_files,
        shot_rel,
    ]
    read_list = ", ".join(f"`{f}`" for f in ["GEMINI.md", *ctx_docs, rubric_rel, *ctx.pack_rubrics])
    prompt = "\n".join([
        f"You are `Visual Pedagogy Critic` auditing `{chapter_rel}` (`1..{total_lines}`).",
        ISOLATION_PROHIBITION,
        f"1. Read {read_list} completely.",
        "2. Inspect `.vue` widgets at their exact Markdown insertion lines plus `book/.vitepress/theme/custom.css`:",
        widget_txt,
        f"3. Inspect light/dark desktop and mobile screenshots in `{shot_rel}` [Status: {cache_status}] using `{rubric_rel}`.",
        READER_IMPACT_STEP4,
    ])
    return SubagentTask(
        role="Visual Pedagogy Critic",
        type_name="research",
        rubric_path=rubric_rel,
        allowed_files=allowed,
        prompt=prompt,
    )


def render_code_shard_tasks(
    code_rel: str,
    span: ShardSpan,
    idx: int,
    total: int,
    header_end: int,
    context_files: list[str],
) -> list[SubagentTask]:
    """Emit frozen-prompt Architecture & Code Clarity tasks for one code shard."""
    allowed_base = ["GEMINI.md", ".agents/skills/code-author/SKILL.md", *context_files]
    hdr_note = (
        f"Read module context header `L1..L{header_end}` plus primary lines **L{span.start_line}..L{span.end_line}**"
        if idx > 1 and header_end > 0
        else f"Audit `{code_rel}` lines **L{span.start_line}..L{span.end_line}**"
    )
    shard_suffix = f" ({code_rel} Shard {idx}/{total})" if total > 1 else f" ({code_rel})"
    tasks: list[SubagentTask] = []
    for role_base, rubric_key in (
        ("Architecture & Spec-Correctness Auditor", "code_arch"),
        ("Code Readability & Literary Clarity Critic", "code_clarity"),
    ):
        rubric_rel = RUBRIC_PATHS[rubric_key]
        prompt = "\n".join([
            f"You are `{role_base}` auditing `{code_rel}` (Shard {idx}/{total}).",
            ISOLATION_PROHIBITION,
            f"1. Read `GEMINI.md`, `.agents/skills/code-author/SKILL.md`, and `{rubric_rel}` completely.",
            f"2. {hdr_note} of `{code_rel}` alongside paired spec/test files: {', '.join(context_files) or '(none)'}.",
            "3. Check every rubric criterion systematically. Report P0/P1/P2 findings with line numbers, or `ZERO P0/P1/P2 DEFECTS FOUND`.",
        ])
        tasks.append(
            SubagentTask(
                role=f"{role_base}{shard_suffix}",
                type_name="research",
                rubric_path=rubric_rel,
                allowed_files=[*allowed_base, rubric_rel, f"{code_rel}#L{span.start_line}-L{span.end_line}"],
                prompt=prompt,
            )
        )
    return tasks


def render_diff_guardian_task(
    target_label: str, base_ref: str, diff_rel: str, extra_files: list[str]
) -> SubagentTask:
    """Render the Step 3 before/after flow and boilerplate regression guardian task."""
    rubric_rel = RUBRIC_PATHS[RubricKey.DIFF_GUARDIAN]
    prompt = "\n".join([
        f"You are `Diff & Flow Regression Guardian` inspecting changes to `{target_label}` since `{base_ref}`.",
        f"ISOLATION RULE: Inspect only `{diff_rel}`, `GEMINI.md`, `{rubric_rel}`, and listed targets. "
        "Do NOT read `/tmp/`, `*triage*`, `*calibration_log*`, `docs/calibration/*`, `git log`, `gh`, or session logs.",
        f"1. Read `GEMINI.md` and `{rubric_rel}` completely.",
        f"2. Read `{diff_rel}` completely (pre-generated unified diff including CSS/widgets/untracked files).",
        (
            "3. Flag any edit that worsens prose flow, introduces prose-math walls, pastes repetitive "
            "rule-compliance boilerplate across items, deletes invariants, or creates forward references."
        ),
        "4. Report P0/P1/P2 regressions with exact lines/hunks, or output `ZERO P0/P1/P2 DEFECTS FOUND`.",
    ])
    return SubagentTask(
        role="Diff & Flow Regression Guardian",
        type_name="research",
        rubric_path=rubric_rel,
        allowed_files=["GEMINI.md", rubric_rel, diff_rel, *extra_files],
        prompt=prompt,
    )
