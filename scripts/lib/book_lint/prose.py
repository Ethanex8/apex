"""Textbook prose, typography, heading, template v1, and word-budget validation.

Purpose:
  Enforce heading clarity, calm widget/block introductions, notation alignment,
  backtick discipline, bold/term adjacency, semantic line breaks, sentence word
  caps, SD-01 chapter prose budgets, and `CHAPTER_TEMPLATE.md` (`v1`) structure.

Usage:
  from lib.book_lint.prose import validate_prose_line, validate_template_and_budget

Invariants:
  - Pure stdlib-only with zero PyYAML or third-party dependencies.
"""

from __future__ import annotations

import re
from pathlib import Path

from lib.book_lint.blocks import flush_unused_gates, validate_markdown_links
from lib.book_lint.config import (
    ABBREV_RE,
    ABRUPT_IMPERATIVE_RE,
    BACKTICK_COUNT_NOUN_RE,
    BACKTICK_NUM_HYPHEN_RE,
    BACKTICK_UNIT_RE,
    BARE_PROSE_LINE_RE,
    BLOCKQUOTE_PREFIX_RE,
    BOLD_SPAN_RE,
    BOOK_GATE_RE,
    CHAPTER_BANNER_NOISE_RE,
    CHAPTER_PREFIX_RE,
    COMMA_NUM_IN_CODE_RE,
    CONVERSATIONAL_CRUTCH_RE,
    COORDINATE_BIT_RE,
    DATASHEET_SHORTHAND_RE,
    DEFAULT_PROSE_NON_CODE_TERMS,
    DETACHED_TERM_DEF_RE,
    DRILL_SUBHEADING_RE,
    EXAMPLE_SUBHEADING_RE,
    HEADING_RE,
    HTML_TAG_LINE_RE,
    LIST_LEAD_BOLD_RE,
    LIST_OPEN_RE,
    MATH_PAREN_TOKEN_RE,
    MAX_CHAPTER_PROSE_WORDS,
    MAX_CHAPTER_TITLE_WORDS,
    MAX_CYU_QUESTIONS,
    MAX_KEY_IDEAS_BULLETS,
    MAX_OBJECTIVES_BULLETS,
    MAX_PROSE_BOLD_WORDS,
    MAX_PROSE_COORDINATE_REFS,
    MAX_SECTION_HEADING_WORDS,
    MAX_SENTENCE_WORDS,
    MIN_CYU_QUESTIONS,
    MIN_KEY_IDEAS_BULLETS,
    MIN_OBJECTIVES_BULLETS,
    MULTI_SENTENCE_RE,
    PRACTICE_HEADING_RE,
    PREREQ_CALLOUT_RE,
    SECTION_NUM_PREFIX_RE,
    SOFT_CHAPTER_PROSE_WORDS,
    SOFT_SENTENCE_WORDS,
    STEP_ID_PROSE_RE,
    TEMPLATE_MIN_CHAPTER_LINES,
    TEX_IN_CODE_RE,
    VOLATILE_STATS_RE,
    WIDGET_POST_CAPTION_RE,
    ChapterScanState,
    append_unique,
    strip_inline_code_and_math,
)
from lib.book_sync import MD_LINK_RE
from lib.enums import BookGate
from lib.markdown import (
    H1_RE,
    INLINE_CODE_SPAN_RE,
    INLINE_MATH_RE,
    VUE_TAG_RE,
    iter_markdown_lines,
)


def check_prose_hygiene(
    raw_line: str,
    idx: int,
    rel_chap: Path,
    errors: list[str],
    allow_enum: bool = False,
    is_digital_hw: bool = True,
    strict_v1: bool = False,
) -> None:
    """Reject GFM strikethrough, bare prose line numbers, crutches, and pack-scoped bit-slice walls."""
    prose_only = strip_inline_code_and_math(raw_line)
    if prose_only.count("~") >= 2 and "~~" not in prose_only:
        append_unique(
            errors,
            f"[{rel_chap}:{idx}] Multiple '~' in prose triggers GFM strikethrough; "
            "use 'about'/'roughly' or wrap in backticks",
        )
    if m := CONVERSATIONAL_CRUTCH_RE.search(prose_only):
        append_unique(
            errors,
            f"[{rel_chap}:{idx}] Conversational crutch '{m.group(0)}'; state the technical motivation directly",
        )
    if is_digital_hw:
        if m := DATASHEET_SHORTHAND_RE.search(raw_line):
            append_unique(
                errors,
                f"[{rel_chap}:{idx}] Cryptic bit-slice shorthand '{m.group(0)}'; use explicit 'Bits A..B' labels",
            )
        if not allow_enum and not raw_line.lstrip().startswith("|"):
            coord_hits = COORDINATE_BIT_RE.findall(prose_only)
            if len(coord_hits) > MAX_PROSE_COORDINATE_REFS:
                append_unique(
                    errors,
                    f"[{rel_chap}:{idx}] Coordinate-recitation prose wall ({len(coord_hits)} 'Bits ...' refs); "
                    f"present bit-slice maps in a Markdown table (or add '<!-- book-gate: {BookGate.ALLOW_ENUMERATIVE_PROSE} (<reason>) -->')",
                )
    if strict_v1:
        if m := STEP_ID_PROSE_RE.search(raw_line):
            append_unique(
                errors,
                f"[{rel_chap}:{idx}] Internal roadmap step ID '{m.group(0)}' leaked into reader prose",
            )
        if m := VOLATILE_STATS_RE.search(prose_only):
            append_unique(
                errors,
                f"[{rel_chap}:{idx}] Volatile run metric '{m.group(0)}' in prose; describe invariants instead",
            )

    without_links = MD_LINK_RE.sub("", raw_line)
    without_comments = re.sub(r"<!--.*?-->", "", without_links)
    without_math = INLINE_MATH_RE.sub("", without_comments)
    if m := BARE_PROSE_LINE_RE.search(without_math):
        append_unique(
            errors,
            f"[{rel_chap}:{idx}] Unanchored prose line number '{m.group(0).strip()}'; "
            "name the construct directly or use an anchored code link",
        )


def _check_section_heading_rules(
    rel_chap: Path, idx: int, hashes: str, body: str, core: str, errors: list[str]
) -> None:
    """Enforce punctuation, word-count, backtick, and anti-drill rules on `##`/`###`/`####` headings."""
    if hashes in ("##", "###", "####") and EXAMPLE_SUBHEADING_RE.match(core):
        append_unique(
            errors,
            f"[{rel_chap}:{idx}] Standalone example heading '{body}' is banned; "
            "weave concrete numbers naturally into section prose",
        )
    if ":" in core:
        append_unique(
            errors,
            f"[{rel_chap}:{idx}] Section heading '{body}' contains ':'; "
            "use a single direct topic phrase without 'Hook: Subtitle' colons",
        )
    if "&" in core:
        append_unique(
            errors,
            f"[{rel_chap}:{idx}] Section heading '{body}' uses '&'; write 'and' or focus on the primary topic",
        )
    paren_check = MATH_PAREN_TOKEN_RE.sub("MATH", core)
    if "(" in paren_check or ")" in paren_check:
        append_unique(
            errors,
            f"[{rel_chap}:{idx}] Section heading '{body}' contains parenthetical clutter; "
            "move symbols and details into prose",
        )
    if "`" in core:
        append_unique(
            errors,
            f"[{rel_chap}:{idx}] Section heading '{body}' wraps words in backticks; use plain English in headings",
        )
    if len(core.split()) > MAX_SECTION_HEADING_WORDS:
        append_unique(
            errors,
            f"[{rel_chap}:{idx}] Section heading '{core}' exceeds {MAX_SECTION_HEADING_WORDS} words "
            f"({len(core.split())}); tighten to the primary topic",
        )
    if hashes == "##" and core.lower() != "check your understanding" and PRACTICE_HEADING_RE.match(core):
        append_unique(
            errors,
            f"[{rel_chap}:{idx}] Problem/exercise section heading '{body}' is banned; "
            "use '## Check Your Understanding' or weave calculations into prose",
        )
    if hashes in ("###", "####") and DRILL_SUBHEADING_RE.match(core):
        append_unique(
            errors,
            f"[{rel_chap}:{idx}] Quiz/problem drill '{body}' is banned; "
            "weave concrete calculations naturally into section prose instead",
        )


def validate_heading_style(
    rel_chap: Path, idx: int, stripped: str, state: ChapterScanState, errors: list[str]
) -> bool:
    """Validate `#`/`##`/`###` conciseness and punctuation, updating `state` and returning True on headings."""
    if h1_m := H1_RE.match(stripped):
        state.seen_h1 = True
        state.seen_h1_prose = False
        core = CHAPTER_PREFIX_RE.sub("", h1_m.group(1).strip()).strip()
        if len(core.split()) > MAX_CHAPTER_TITLE_WORDS or any(ch in core for ch in ("&", ":", ",")):
            append_unique(
                errors,
                f"[{rel_chap}:{idx}] Chapter H1 title '{core}' must be concise "
                f"(<= {MAX_CHAPTER_TITLE_WORDS} words, primary topic only without '&', ':', or ',')",
            )
        return True

    hm = HEADING_RE.match(stripped)
    if not hm:
        return False
    hashes, body = hm.group(1), hm.group(2).strip()
    if hashes == "##":
        if not state.seen_h2 and state.seen_h1 and not state.seen_h1_prose:
            append_unique(
                errors,
                f"[{rel_chap}:{idx}] Chapter jumps straight from H1 into '{body}' without introductory prose",
            )
        state.seen_h2 = True
    core = SECTION_NUM_PREFIX_RE.sub("", body).strip()
    _check_section_heading_rules(rel_chap, idx, hashes, body, core, errors)
    state.pending_heading = (idx, body)
    return True


def check_frontmatter_banner(
    rel_chap: Path, idx: int, stripped: str, state: ChapterScanState, errors: list[str]
) -> None:
    """Ban front-matter metadata blockquotes, reading-time tags, and figure inventories before first `##`."""
    if state.seen_h2 or not stripped:
        return
    if stripped.startswith(">"):
        append_unique(
            errors,
            f"[{rel_chap}:{idx}] Front-matter blockquote banner before first '##' section is banned; "
            "open directly with introductory prose",
        )
    elif not HTML_TAG_LINE_RE.match(stripped):
        state.seen_h1_prose = True
    if m := CHAPTER_BANNER_NOISE_RE.search(stripped):
        append_unique(
            errors,
            f"[{rel_chap}:{idx}] Front-matter metadata/TOC/figure inventory ('{m.group(0)}') is banned; "
            "let the sidebar TOC speak for itself",
        )


def check_backtick_hygiene(
    raw_line: str,
    idx: int,
    rel_chap: Path,
    errors: list[str],
    prose_terms: frozenset[str] = DEFAULT_PROSE_NON_CODE_TERMS,
    avoid_math: tuple[str, ...] = (),
    warnings: list[str] | None = None,
    strict_v1: bool = False,
) -> None:
    """Ban backticks on registered prose terms/units/TeX and flag non-canonical math aliases."""
    for match in INLINE_CODE_SPAN_RE.finditer(raw_line):
        code_txt = match.group(2).strip()
        if code_txt in prose_terms:
            append_unique(
                errors,
                f"[{rel_chap}:{idx}] Non-code acronym or proper noun '`{code_txt}`' wrapped in backticks; "
                "reserve backticks for literal code identifiers, instructions, and paths",
            )
        if not code_txt.startswith(('f"', "f'", 'F"', "F'")) and TEX_IN_CODE_RE.search(code_txt):
            append_unique(
                errors,
                f"[{rel_chap}:{idx}] Raw LaTeX subscript/superscript inside backticks '`{code_txt}`'; "
                "render math with '$...$' instead of code font",
            )
        if cm := COMMA_NUM_IN_CODE_RE.search(code_txt):
            append_unique(
                errors,
                f"[{rel_chap}:{idx}] Comma-formatted prose number '{cm.group(0)}' inside backticks '`{code_txt}`'; "
                "use plain prose numbers or Python '_' digit separators",
            )
    without_math = INLINE_MATH_RE.sub("", raw_line)
    for pat in (BACKTICK_NUM_HYPHEN_RE, BACKTICK_UNIT_RE, BACKTICK_COUNT_NOUN_RE):
        if m := pat.search(without_math):
            append_unique(
                errors,
                f"[{rel_chap}:{idx}] Prose number/measurement '{m.group(0)}' uses backticks; "
                "write plain numbers and units without backticks",
            )
    if avoid_math:
        for mm in INLINE_MATH_RE.finditer(raw_line):
            m_txt = mm.group(0)
            for alias in avoid_math:
                if alias in m_txt:
                    msg = f"[{rel_chap}:{idx}] Non-canonical notation '{alias}' violates docs/notation.yaml"
                    append_unique(errors if strict_v1 else (warnings if warnings is not None else errors), msg)


def check_bold_and_term_adjacency(raw_line: str, idx: int, rel_chap: Path, errors: list[str]) -> None:
    """Require `(**term**)` immediately adjacent to its noun phrase and cap rhetorical bold spans."""
    code_masked = INLINE_MATH_RE.sub("MATH", INLINE_CODE_SPAN_RE.sub("CODE", raw_line))
    if m := DETACHED_TERM_DEF_RE.search(code_masked):
        append_unique(
            errors,
            f"[{rel_chap}:{idx}] Detached term definition '{m.group(0)}'; "
            "place (**term**) immediately after the noun phrase it defines",
        )
    if raw_line.lstrip().startswith("|"):
        return
    body = LIST_LEAD_BOLD_RE.sub("", code_masked)
    for bm in BOLD_SPAN_RE.finditer(body):
        span = bm.group(1).strip()
        if len(span.split()) > MAX_PROSE_BOLD_WORDS:
            append_unique(
                errors,
                f"[{rel_chap}:{idx}] Overlong bold phrase '**{span}**' ({len(span.split())} words > "
                f"{MAX_PROSE_BOLD_WORDS}); reserve boldface for defined technical terms",
            )


def check_semantic_line_breaks(
    raw_line: str, idx: int, rel_chap: Path, allow_multi: bool, errors: list[str]
) -> None:
    """Enforce one sentence per Markdown prose line without trailing two-space hard `<br>` breaks."""
    if raw_line.endswith("  "):
        append_unique(
            errors,
            f"[{rel_chap}:{idx}] Trailing two-space hard '<br>' break; "
            "use single-newline semantic line breaks (one sentence per line)",
        )
    stripped = raw_line.strip()
    if allow_multi or not stripped or stripped.startswith(("#", "|")) or HTML_TAG_LINE_RE.match(stripped):
        return
    unlinked = re.sub(r"\s*\(\[[^\]]+\]\([^)]+\)\)\s*$", "", stripped)
    unlinked = MD_LINK_RE.sub(lambda m: m.group(1), unlinked)
    masked = INLINE_MATH_RE.sub("MATH", INLINE_CODE_SPAN_RE.sub("CODE", unlinked))
    masked = BLOCKQUOTE_PREFIX_RE.sub("", masked)
    masked = LIST_OPEN_RE.sub("", masked)
    masked = ABBREV_RE.sub("ABBR", masked)
    if MULTI_SENTENCE_RE.search(masked):
        append_unique(
            errors,
            f"[{rel_chap}:{idx}] Multiple sentences on one Markdown line; "
            "break prose into one sentence per line for clean PR review",
        )


def check_sentence_length(
    raw_line: str,
    idx: int,
    rel_chap: Path,
    allow_long: bool,
    errors: list[str],
    warnings: list[str] | None = None,
) -> None:
    """Enforce hard 40-word sentence cap and soft 32-word warning with `$...$` collapsed to one token."""
    stripped = raw_line.strip()
    if (
        allow_long
        or not stripped
        or stripped.startswith(("#", "|", "<<<"))
        or HTML_TAG_LINE_RE.match(stripped)
        or VUE_TAG_RE.match(stripped)
    ):
        return
    unlinked = MD_LINK_RE.sub(lambda m: m.group(1), stripped)
    math_collapsed = INLINE_MATH_RE.sub("MATH", unlinked)
    cleaned = LIST_OPEN_RE.sub("", BLOCKQUOTE_PREFIX_RE.sub("", math_collapsed))
    words = len(cleaned.split())
    if words > MAX_SENTENCE_WORDS:
        append_unique(
            errors,
            f"[{rel_chap}:{idx}] Prose sentence has {words} words (limit {MAX_SENTENCE_WORDS}); "
            f"split into shorter sentences (or add '<!-- book-gate: {BookGate.ALLOW_LONG_SENTENCE} (<reason>) -->')",
        )
    elif words > SOFT_SENTENCE_WORDS and warnings is not None:
        append_unique(
            warnings,
            f"[{rel_chap}:{idx}] Prose sentence has {words} words (soft target {SOFT_SENTENCE_WORDS}); "
            "consider splitting for textbook clarity",
        )


def check_heading_opening(
    rel_chap: Path,
    pending_heading: tuple[int, str] | None,
    stripped: str,
    opened_fence: bool,
    errors: list[str],
) -> tuple[int, str] | None:
    """Ensure every non-Exercise `##`/`###` heading opens with a calm introductory prose sentence."""
    if pending_heading is None:
        return None
    if not stripped or stripped.startswith("<!--"):
        return pending_heading
    h_ln, h_txt = pending_heading
    if opened_fence:
        append_unique(
            errors,
            f"[{rel_chap}:{h_ln}] Heading '{h_txt}' jumps straight into a code/diagram block without an intro sentence",
        )
    elif VUE_TAG_RE.match(stripped):
        append_unique(
            errors,
            f"[{rel_chap}:{h_ln}] Heading '{h_txt}' jumps straight into a Vue widget without an intro sentence",
        )
    elif stripped.startswith("<<<"):
        append_unique(
            errors,
            f"[{rel_chap}:{h_ln}] Heading '{h_txt}' jumps straight into a code transclusion without an intro sentence",
        )
    elif stripped.startswith("|") or LIST_OPEN_RE.match(stripped) or stripped.startswith("$$"):
        append_unique(
            errors,
            f"[{rel_chap}:{h_ln}] Heading '{h_txt}' jumps straight into a list/table/equation without an intro sentence",
        )
    elif m := ABRUPT_IMPERATIVE_RE.match(stripped):
        append_unique(
            errors,
            f"[{rel_chap}:{h_ln}] Heading '{h_txt}' opens abruptly with '{m.group(0)}...'; add a conceptual bridge first",
        )
    return None


def validate_prose_line(
    raw_line: str,
    stripped: str,
    idx: int,
    rel_chap: Path,
    resolved_chap: Path,
    resolved_root: Path,
    state: ChapterScanState,
    file_cache: dict[Path, list[str]],
    errors: list[str],
    *,
    prose_terms: frozenset[str] = DEFAULT_PROSE_NON_CODE_TERMS,
    avoid_math: tuple[str, ...] = (),
    is_digital_hw: bool = True,
    strict_v1: bool = False,
) -> None:
    """Validate headings, front-matter banners, links, backticks, bold spans, sentence length, and line breaks."""
    if validate_heading_style(rel_chap, idx, stripped, state, errors):
        flush_unused_gates(rel_chap, state.pending_gates, keep_slice=False, errors=errors)
        return

    allow_multi = bool(stripped and state.pending_gates.pop(BookGate.ALLOW_MULTI_SENTENCE_LINE, None) is not None)
    allow_enum = bool(stripped and state.pending_gates.pop(BookGate.ALLOW_ENUMERATIVE_PROSE, None) is not None)
    allow_long = bool(stripped and state.pending_gates.pop(BookGate.ALLOW_LONG_SENTENCE, None) is not None)
    if stripped:
        flush_unused_gates(rel_chap, state.pending_gates, keep_slice=False, errors=errors)
    check_frontmatter_banner(rel_chap, idx, stripped, state, errors)
    state.pending_heading = check_heading_opening(rel_chap, state.pending_heading, stripped, False, errors)
    state.anchor_count += validate_markdown_links(
        raw_line, idx, rel_chap, resolved_chap, resolved_root, file_cache, errors
    )
    check_prose_hygiene(
        raw_line, idx, rel_chap, errors, allow_enum=allow_enum, is_digital_hw=is_digital_hw, strict_v1=strict_v1
    )
    check_backtick_hygiene(
        raw_line,
        idx,
        rel_chap,
        errors,
        prose_terms=prose_terms,
        avoid_math=avoid_math,
        warnings=state.warnings,
        strict_v1=strict_v1,
    )
    check_bold_and_term_adjacency(raw_line, idx, rel_chap, errors)
    check_semantic_line_breaks(raw_line, idx, rel_chap, allow_multi, errors)
    check_sentence_length(raw_line, idx, rel_chap, allow_long, errors, state.warnings)


def _slugify_heading(raw_heading: str) -> str:
    """Replicate VitePress `config.mts` markdown heading anchor slugification."""
    s = raw_heading.strip().lower()
    s = re.sub(r"[\u2013\u2014]", "-", s)
    s = re.sub(r"[^\w\u00C0-\u024f\s-]", "", s)
    s = re.sub(r"[\s_-]+", "-", s)
    return s.strip("-")


def _count_prose_words(lines: list[str]) -> tuple[int, bool]:
    """Count main-body prose words (before optional `## Derivations`) and detect `allow-long-chapter`."""
    allow_long_chap = False
    words = 0
    for ml in iter_markdown_lines(lines, track_math=True):
        stripped = ml.stripped
        if not ml.in_fence and not ml.fence_toggled:
            if BookGate.ALLOW_LONG_CHAPTER in stripped and BOOK_GATE_RE.match(stripped):
                allow_long_chap = True
                continue
            if (m := HEADING_RE.match(stripped)) and m.group(1) == "##" and m.group(2).strip().lower() == "derivations":
                break
        if ml.fence_toggled or ml.in_fence or ml.math_toggled or ml.in_math:
            continue
        if not stripped or stripped.startswith(("<<<", "<", "<!--", ":::")):
            continue
        if stripped.startswith("|") and re.match(r"^\|[\s:|\-]+\|$", stripped):
            continue
        words += len(INLINE_MATH_RE.sub("MATH", stripped.lstrip("#| ")).split())
    return words, allow_long_chap


def validate_widget_leadins(lines: list[str], rel_chap: Path, errors: list[str]) -> None:
    """Enforce SD-05: prose lead-in ending in `:` before every widget and no `above` post-caption."""
    for ml in iter_markdown_lines(lines):
        if ml.fence_toggled or ml.in_fence or not VUE_TAG_RE.match(ml.stripped):
            continue
        idx, stripped = ml.line_no, ml.stripped
        prev_ln = next(
            (lines[j].strip() for j in range(idx - 2, -1, -1) if lines[j].strip() and not lines[j].strip().startswith("<!--")),
            "",
        )
        if not prev_ln or prev_ln.startswith(("#", "|", "<", "```")) or not prev_ln.endswith(":"):
            append_unique(
                errors,
                f"[{rel_chap}:{idx}] Widget '{stripped}' must follow a prose lead-in sentence ending in ':' (SD-05)",
            )
        next_ln = next((lines[j].strip() for j in range(idx, len(lines)) if lines[j].strip()), "")
        if next_ln and WIDGET_POST_CAPTION_RE.match(next_ln):
            append_unique(
                errors,
                f"[{rel_chap}:{idx + 1}] Post-widget caption uses 'above'; describe what to observe in the pre-widget lead-in",
            )


def validate_template_sections(
    lines: list[str], rel_chap: Path, errors: list[str], warnings: list[str] | None = None
) -> None:
    """Enforce `CHAPTER_TEMPLATE.md` (`v1`) `## Key Ideas`, optional objectives/CYU, and Prerequisites tip."""
    slugs: set[str] = set()
    sections: dict[str, list[str]] = {}
    pre_h2: list[str] = []
    cur_h2: str | None = None
    for ml in iter_markdown_lines(lines):
        if ml.fence_toggled or ml.in_fence:
            continue
        stripped = ml.stripped
        if hm := HEADING_RE.match(stripped):
            slugs.add(_slugify_heading(hm.group(2)))
            if hm.group(1) == "##":
                cur_h2 = hm.group(2).strip()
                sections.setdefault(cur_h2, [])
                continue
        if cur_h2 is None:
            pre_h2.append(stripped)
        else:
            sections[cur_h2].append(stripped)

    if warnings is not None and not any(PREREQ_CALLOUT_RE.match(ln) for ln in pre_h2):
        append_unique(
            warnings,
            f"[{rel_chap}] Missing '::: tip Prerequisites & Canonical Reading' callout before first '##' (SD-01)",
        )
    obj_bullets = [ln for ln in pre_h2 if re.match(r"^[-*+]\s+\S+", ln)]
    if obj_bullets and not (MIN_OBJECTIVES_BULLETS <= len(obj_bullets) <= MAX_OBJECTIVES_BULLETS):
        append_unique(
            errors,
            f"[{rel_chap}] Template v1 pre-section objectives must have {MIN_OBJECTIVES_BULLETS}–{MAX_OBJECTIVES_BULLETS} "
            f"bullets when present, found {len(obj_bullets)}",
        )
    if "Key Ideas" not in sections:
        append_unique(errors, f"[{rel_chap}] Template v1 requires a closing '## Key Ideas' section")
    else:
        ki_bullets = [ln for ln in sections["Key Ideas"] if re.match(r"^[-*+]\s+\S+", ln)]
        if not (MIN_KEY_IDEAS_BULLETS <= len(ki_bullets) <= MAX_KEY_IDEAS_BULLETS):
            append_unique(
                errors,
                f"[{rel_chap}] '## Key Ideas' requires {MIN_KEY_IDEAS_BULLETS}–{MAX_KEY_IDEAS_BULLETS} bullets, "
                f"found {len(ki_bullets)}",
            )
    if "Check Your Understanding" in sections:
        cyu = [ln for ln in sections["Check Your Understanding"] if re.match(r"^\d+\.\s+\S+", ln)]
        if not (MIN_CYU_QUESTIONS <= len(cyu) <= MAX_CYU_QUESTIONS):
            append_unique(
                errors,
                f"[{rel_chap}] '## Check Your Understanding' requires {MIN_CYU_QUESTIONS}–{MAX_CYU_QUESTIONS} "
                f"numbered questions when present, found {len(cyu)}",
            )
        for q in cyu:
            anchors = re.findall(r"\(#([A-Za-z0-9_-]+)\)", q)
            if not anchors or any(a not in slugs for a in anchors):
                append_unique(errors, f"[{rel_chap}] Check Your Understanding item must link a valid '#section-slug': {q[:60]}")


def validate_template_and_budget(
    lines: list[str],
    rel_chap: Path,
    errors: list[str],
    warnings: list[str] | None,
    has_template_v1: bool,
) -> None:
    """Check `SD-01` word budgets and enforce `v1` template gates across real chapters (>40 lines)."""
    enforce_v1 = has_template_v1 or len(lines) > TEMPLATE_MIN_CHAPTER_LINES
    prose_words, allow_long_chap = _count_prose_words(lines)
    if prose_words > MAX_CHAPTER_PROSE_WORDS and enforce_v1 and not allow_long_chap:
        append_unique(
            errors,
            f"[{rel_chap}] Chapter has {prose_words} prose words (hard limit {MAX_CHAPTER_PROSE_WORDS}, SD-01; "
            f"move reference specs to an appendix or add '<!-- book-gate: {BookGate.ALLOW_LONG_CHAPTER} (<reason>) -->')",
        )
    elif prose_words > SOFT_CHAPTER_PROSE_WORDS and warnings is not None:
        append_unique(
            warnings,
            f"[{rel_chap}] Chapter has {prose_words} prose words (soft target {SOFT_CHAPTER_PROSE_WORDS}, SD-01)",
        )
    if enforce_v1:
        if not has_template_v1:
            append_unique(
                errors,
                f"[{rel_chap}] Missing required '<!-- chapter-template: v1 -->' declaration near top of chapter",
            )
        validate_template_sections(lines, rel_chap, errors, warnings)
        validate_widget_leadins(lines, rel_chap, errors)
