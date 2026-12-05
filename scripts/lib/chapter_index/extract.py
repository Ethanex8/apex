"""Extract heading spans, novel symbols/terms, widgets, and downstream consumers.

Purpose:
  Scan Markdown chapters using CommonMark §4.5 fence and `$$` math state so each
  chapter yields an immutable `ChapterMeta` structural and vocabulary summary.

Usage:
  from lib.chapter_index.extract import build_chapter_meta, discover_chapters_in_book_order

Invariants:
  - Never treats headings or bold markers inside fenced code blocks as section structure.
  - Limits per-section and per-chapter lists to deterministic bounded budgets.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from lib.enums import HeadingLevel
from lib.markdown import (
    H1_RE,
    H2_RE,
    H3_RE,
    IDENT_CODE_SPAN_RE,
    INLINE_MATH_RE,
    MATH_SYMBOL_RE,
    TERM_BOLD_RE,
    VUE_TAG_RE,
    iter_markdown_lines,
)
from lib.paths import ROOT_DIR, chapter_md_path, discover_chapter_files, resolve_root
from lib.roadmap_parser import parse_roadmap_book_chapters

SHORT_REF_MAX_CHARS = 22
MAX_SECTION_TERMS = 4
MAX_SECTION_CODE_SYMBOLS = 5
MAX_SECTION_WIDGETS = 3
MAX_SECTION_CONSUMERS = 4
MAX_SUMMARY_TERMS = 3
MAX_SUMMARY_CODE_SYMBOLS = 4
MAX_CHAPTER_TERMS = 40
MAX_CHAPTER_CODE_SYMBOLS = 30
MAX_CHAPTER_MATH_SYMBOLS = 25
MIN_SYMBOL_LEN = 3
MIN_TERM_NEEDLE_LEN = 6
MIN_HEADING_WORD_LEN = 8
TITLE_SCAN_LINE_LIMIT = 20

MD_SYMBOL_RE = re.compile(r"\[`([A-Za-z_][A-Za-z0-9_.]*)`\]\([^)]+\)")

GENERIC_STOPWORDS = frozenset({
    "and", "the", "for", "with", "from", "into", "via", "using", "based",
    "core", "base", "step", "bits", "bit", "byte", "word", "halfword",
    "true", "false", "none", "else", "self", "val", "res", "ret", "tmp",
    "out", "note", "solution", "worked", "summary", "check", "example",
    "for example", "notice", "hardware", "software",
})
_GENERIC_H_WORDS = frozenset({
    "integers", "integer", "arithmetic", "circuits", "hardware", "software",
    "summary", "problem", "problems", "general", "register", "registers",
})


@dataclass
class SubsectionMeta:
    """Factual structural and symbol summary for one `##` or `###` span."""

    level: HeadingLevel
    label: str
    short_ref: str
    start_line: int
    end_line: int
    line_count: int
    pct_chapter: float
    defined_terms: list[str] = field(default_factory=list)
    code_symbols: list[str] = field(default_factory=list)
    widgets: list[str] = field(default_factory=list)
    consumers: list[str] = field(default_factory=list)
    raw_text_lower: str = ""


@dataclass
class ChapterInventory:
    """Extracted prose word count and unique terms/symbols across one chapter."""

    prose_words: int
    terms: list[str]
    code_symbols: list[str]
    math_symbols: list[str]


@dataclass
class ChapterMeta:
    """Parsed title, line/word metrics, symbols, and section list for one chapter."""

    title: str
    total_lines: int
    prose_words: int
    sections: list[SubsectionMeta]
    all_terms: list[str] = field(default_factory=list)
    all_code_symbols: list[str] = field(default_factory=list)
    all_math_symbols: list[str] = field(default_factory=list)


def truncate_label(text: str, limit: int = SHORT_REF_MAX_CHARS) -> str:
    """Truncate `text` to at most `limit` characters on a word boundary when possible."""
    cleaned = text.strip()
    if limit <= 1:
        return cleaned[: max(0, limit)]
    if len(cleaned) <= limit:
        return cleaned
    head = cleaned[: limit - 1].rstrip()
    word_cut = head.rsplit(" ", 1)[0] if " " in head else head
    return f"{word_cut}…"


def discover_chapters_in_book_order(root_dir: Path | None = None) -> list[Path]:
    """Return existing `systems/*/chapters/*.md` files sorted by `roadmap.yaml` `book.parts` order."""
    resolved_root = resolve_root(root_dir, ROOT_DIR)
    disk_files = discover_chapter_files(resolved_root)
    roadmap_path = resolved_root / "roadmap.yaml"
    if not roadmap_path.is_file():
        return disk_files

    ordered: list[Path] = []
    seen: set[Path] = set()
    for chap in parse_roadmap_book_chapters(roadmap_path):
        if chap.system and chap.slug:
            cand = chapter_md_path(chap.system, chap.slug, resolved_root).resolve()
            if cand.is_file() and cand not in seen:
                ordered.append(cand)
                seen.add(cand)

    for extra in disk_files:
        res = extra.resolve()
        if res not in seen:
            ordered.append(res)
    return ordered


def _short_section_ref(heading: str, current_h2_num: str, sub_idx: int) -> str:
    """Format a compact section identifier like `Sec 2` or `2.4`."""
    if heading.startswith("## "):
        m = re.match(r"^##\s+(\d+)\.", heading)
        return f"Sec {m.group(1)}" if m else truncate_label(heading[3:])
    if current_h2_num:
        return f"{current_h2_num}.{sub_idx}"
    return truncate_label(heading[4:])


def _extract_spans(lines: list[str]) -> list[SubsectionMeta]:
    """Parse all `##` and `###` headings and contiguous line ranges from `lines`."""
    headers: list[tuple[HeadingLevel, int, str]] = []
    for ml in iter_markdown_lines(lines):
        if ml.fence_toggled or ml.in_fence:
            continue
        if H2_RE.match(ml.stripped):
            headers.append((HeadingLevel.H2, ml.line_no, ml.stripped))
        elif H3_RE.match(ml.stripped):
            headers.append((HeadingLevel.H3, ml.line_no, ml.stripped))

    total = max(1, len(lines))
    metas: list[SubsectionMeta] = []
    cur_h2_num = ""
    sub_idx = 0
    for pos, (lvl, start, text) in enumerate(headers):
        if lvl == HeadingLevel.H2:
            m = re.match(r"^##\s+(\d+)\.", text)
            cur_h2_num = m.group(1) if m else ""
            sub_idx = 0
            end = next(
                (headers[j][1] - 1 for j in range(pos + 1, len(headers)) if headers[j][0] == HeadingLevel.H2),
                len(lines),
            )
        else:
            sub_idx += 1
            end = (headers[pos + 1][1] - 1) if pos + 1 < len(headers) else len(lines)
        count = end - start + 1
        metas.append(
            SubsectionMeta(
                level=lvl,
                label=text.lstrip("#").strip(),
                short_ref=_short_section_ref(text, cur_h2_num, sub_idx),
                start_line=start,
                end_line=end,
                line_count=count,
                pct_chapter=(100.0 * count) / total,
            )
        )
    return metas


def _dedupe_novel(items: list[str], seen_prior: set[str], limit: int) -> list[str]:
    """Collect newly introduced unique items (skipping anything seen in earlier sections)."""
    out: list[str] = []
    for item in items:
        key = item.lower()
        if key in seen_prior:
            continue
        seen_prior.add(key)
        out.append(item)
        if limit > 0 and len(out) >= limit:
            break
    return out


def _populate_meta_tokens(
    meta: SubsectionMeta,
    slice_lines: list[str],
    seen_terms: set[str],
    seen_syms: set[str],
) -> None:
    """Populate newly introduced terms, symbols, and widgets for `meta`."""
    terms: list[str] = []
    symbols: list[str] = []
    widgets: list[str] = []

    for ml in iter_markdown_lines(slice_lines, start_line=meta.start_line):
        if ml.fence_toggled:
            if ml.in_fence and ml.stripped.lstrip("`~").strip().lower().startswith("mermaid"):
                widgets.append(f"mermaid:L{ml.line_no}")
            continue
        if ml.in_fence:
            continue
        stripped = ml.stripped
        if wm := VUE_TAG_RE.match(stripped):
            widgets.append(f"<{wm.group(1)} />")
        for sm in MD_SYMBOL_RE.finditer(stripped):
            tok = sm.group(1)
            if not tok.endswith((".py", ".sv", ".c", ".h", ".sh")):
                symbols.append(tok)
        if not stripped.startswith("|"):
            for bm in TERM_BOLD_RE.finditer(stripped):
                phrase = bm.group(1).strip().rstrip(":")
                if (
                    phrase
                    and phrase.lower() not in GENERIC_STOPWORDS
                    and not phrase.startswith(("Problem ", "Example "))
                ):
                    terms.append(phrase)
        for cm in IDENT_CODE_SPAN_RE.finditer(stripped):
            tok = cm.group(1)
            if tok.lower() not in GENERIC_STOPWORDS and not tok.startswith("0x"):
                symbols.append(tok)

    meta.defined_terms = _dedupe_novel(terms, seen_terms, MAX_SECTION_TERMS)
    meta.code_symbols = _dedupe_novel(symbols, seen_syms, MAX_SECTION_CODE_SYMBOLS)
    meta.widgets = _dedupe_novel(widgets, set(), MAX_SECTION_WIDGETS)
    meta.raw_text_lower = "\n".join(slice_lines).lower()


def _link_downstream_consumers(metas: list[SubsectionMeta]) -> None:
    """Find later subsections referencing newly introduced symbols or terms in each leaf span."""
    leaves = [m for m in metas if m.raw_text_lower]
    for pos, src in enumerate(leaves):
        needles: list[str] = [sym.lower() for sym in src.code_symbols if len(sym) >= MIN_SYMBOL_LEN]
        for term in src.defined_terms[:MAX_SUMMARY_TERMS]:
            norm = re.sub(r"[^a-z0-9\s-]", "", term.lower()).strip()
            if len(norm) >= MIN_TERM_NEEDLE_LEN:
                needles.append(norm)
                if " " in norm:
                    needles.append(norm.replace(" ", "-"))
        for hword in re.findall(rf"[a-z]{{{MIN_HEADING_WORD_LEN},}}", src.label.lower()):
            if hword not in _GENERIC_H_WORDS:
                needles.append(hword)
        if not needles:
            continue
        refs: list[str] = []
        for dst in leaves[pos + 1 :]:
            if any(
                re.search(rf"(?<![a-z0-9_]){re.escape(n)}(?![a-z0-9_])", dst.raw_text_lower)
                for n in needles
            ):
                refs.append(dst.short_ref)
                if len(refs) >= MAX_SECTION_CONSUMERS:
                    break
        src.consumers = refs


def _extract_chapter_inventory(lines: list[str]) -> ChapterInventory:
    """Count prose words and collect deduplicated terms, code symbols, and math symbols."""
    prose_words = 0
    terms: list[str] = []
    code_syms: list[str] = []
    math_syms: list[str] = []

    for ml in iter_markdown_lines(lines, track_math=True):
        if ml.fence_toggled or ml.in_fence or ml.math_toggled:
            continue
        stripped = ml.stripped
        if ml.in_math:
            math_syms.extend(MATH_SYMBOL_RE.findall(stripped))
            continue
        if not stripped or stripped.startswith(("<!--", "<<<", "<", ":::")):
            continue
        if not stripped.startswith(("#", "|")):
            prose_words += len(INLINE_MATH_RE.sub("MATH", stripped).split())
            for bm in TERM_BOLD_RE.finditer(stripped):
                phrase = bm.group(1).strip().rstrip(":")
                if phrase and phrase.lower() not in GENERIC_STOPWORDS:
                    terms.append(phrase)
        for cm in IDENT_CODE_SPAN_RE.finditer(stripped):
            tok = cm.group(1)
            if tok.lower() not in GENERIC_STOPWORDS and not tok.startswith("0x"):
                code_syms.append(tok)
        for mm in INLINE_MATH_RE.finditer(stripped):
            math_syms.extend(MATH_SYMBOL_RE.findall(mm.group(0)))

    return ChapterInventory(
        prose_words=prose_words,
        terms=_dedupe_novel(terms, set(), MAX_CHAPTER_TERMS),
        code_symbols=_dedupe_novel(code_syms, set(), MAX_CHAPTER_CODE_SYMBOLS),
        math_symbols=_dedupe_novel(math_syms, set(), MAX_CHAPTER_MATH_SYMBOLS),
    )


def build_chapter_meta(chap_path: Path) -> ChapterMeta:
    """Parse headings, novel tokens, prose words, and downstream consumers for one chapter file."""
    lines = chap_path.read_text(encoding="utf-8").splitlines()
    title = chap_path.stem
    for raw in lines[:TITLE_SCAN_LINE_LIMIT]:
        if m := H1_RE.match(raw.strip()):
            title = m.group(1).strip()
            break
    metas = _extract_spans(lines)
    seen_terms: set[str] = set()
    seen_syms: set[str] = set()
    for idx, meta in enumerate(metas):
        has_h3 = (
            meta.level == HeadingLevel.H2
            and idx + 1 < len(metas)
            and metas[idx + 1].level == HeadingLevel.H3
        )
        if not has_h3:
            _populate_meta_tokens(
                meta, lines[meta.start_line - 1 : meta.end_line], seen_terms, seen_syms
            )
    _link_downstream_consumers(metas)
    inv = _extract_chapter_inventory(lines)
    return ChapterMeta(
        title=title,
        total_lines=len(lines),
        prose_words=inv.prose_words,
        sections=metas,
        all_terms=inv.terms,
        all_code_symbols=inv.code_symbols,
        all_math_symbols=inv.math_symbols,
    )
