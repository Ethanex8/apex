#!/usr/bin/env python3
"""Validate textbook chapters, Vue SVG widgets, rubrics/skills, and GEMINI rules.

Purpose:
  Enforce zero drift between `systems/*/chapters/*.md` and live source files by
  requiring `<!-- book-sync: <anchor> -->` directives on every `<<<` transclusion,
  enforcing excerpt length caps (`<= 25` lines) and fence/Mermaid legibility limits,
  requiring symbol/title anchors on `#L...` links, enforcing `CHAPTER_TEMPLATE.md`
  (`v1`) structure, `docs/notation.yaml` symbols, widget contrast/SVG font rules, and
  verifying `.agents/skills/*/SKILL.md` plus `GEMINI.md` stay within bullet/line budgets.

Usage:
  python3 scripts/check_book.py

Outputs:
  Prints summary counts of validated chapters, anchors, and skills; exits 1 on violations.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple

from _common import (
    FENCE_OPEN_RE,
    INLINE_MATH_RE,
    ROOT_DIR,
    VUE_COMPONENTS_REL,
    VUE_TAG_RE,
    discover_chapter_files,
    iter_markdown_lines,
    parse_roadmap_book_chapters,
    print_error_list,
    resolve_root,
    split_yaml_frontmatter,
    update_fence_state,
)
from _common import H1_RE as H1_HEADING_RE
from _common import TRANSCLUDE_SLICE_RE as TRANSCLUDE_RE
from _common import resolve_repo_target as resolve_target_file
from code_anchors import AnchorError, resolve_anchor
from sync_book import (
    LINE_FRAG_RE,
    MD_LINK_RE,
    SYNC_DIRECTIVE_RE,
    format_line_fragment,
    infer_implicit_symbol,
    is_inside_outer_backticks,
    parse_anchor_title,
    sync_chapter_text,
)

MAX_TRANSCLUSION_LINES = 25
MAX_ASCII_FENCE_COLS = 80
MAX_CODE_FENCE_COLS = 100
MAX_SKILL_LINES = 120
MAX_RUBRIC_LINES = 100
MAX_RUBRIC_RULES = 12
MAX_SKILL_BULLET_WORDS = 50
SKILL_BULLET_RE = re.compile(r"^\s*(?:[-*+]|\d+\.)\s+(.*)$")
MAX_CHAPTER_TITLE_WORDS = 6
MAX_SECTION_HEADING_WORDS = 8
MAX_PROSE_BOLD_WORDS = 6
MAX_SENTENCE_WORDS = 40
SOFT_SENTENCE_WORDS = 32
SOFT_CHAPTER_PROSE_WORDS = 7000
MAX_CHAPTER_PROSE_WORDS = 9000
MIN_SVG_FONT_SIZE = 9.5
MAX_PROSE_COORDINATE_REFS = 4
MAX_MERMAID_LR_EDGES = 4
TEMPLATE_MIN_CHAPTER_LINES = 40
TEMPLATE_HEADER_SCAN_LINES = 10
MIN_OBJECTIVES_BULLETS = 4
MAX_OBJECTIVES_BULLETS = 6
MIN_KEY_IDEAS_BULLETS = 5
MAX_KEY_IDEAS_BULLETS = 10
MIN_CYU_QUESTIONS = 3
MAX_CYU_QUESTIONS = 6
BLOCKQUOTE_PREFIX_RE = re.compile(r"^(?:>\s*)+")
ASCII_FENCE_LANGS = {"", "text", "txt", "ascii", "diagram"}
REQUIRED_CALIBRATED_SKILLS = ("apex-couch-mentor", "technical-writing-author", "code-author")
RETIRED_SKILL_NAMES = ("apex-textbook-author", "apex-skill-healer", "apex-artifact-author")
DEFAULT_PROSE_NON_CODE_TERMS = frozenset({
    "HDL", "ISA", "ISAs", "ALU", "FPGA", "FPGAs", "RTL", "EDA", "DSP", "LUT", "LUT4",
    "MMIO", "FIFO", "FIFOs", "CSR", "CSRs", "WARL", "IRQ", "IRQs", "ISR", "ISRs",
    "MLP", "SIMD", "RTOS", "PCB", "PCBA", "RAM", "ROM", "SRAM", "BRAM", "SDRAM", "DRAM",
    "QSPI", "QSPI Flash", "Boot ROM", "XIP", "DMA", "SPI", "CAN", "CAN-FD", "GPIO",
    "CLINT", "UART", "RISC-V", "RV32", "RV32I", "RV32M", "RV32IM", "Zicsr", "Xapex",
    "Xapex MAC", "MAC", "SystemVerilog", "Verilog", "Verilator", "Yosys", "nextpnr",
    "KiCad", "MuJoCo", "Python", "Linux", "ARM", "x86", "x86-64", "JVM", "POSIX",
    "CPU", "SoC", "NPU", "GPU", "M-mode", "RO", "WO",
    "MIE", "MPIE", "MPP", "MSIE", "MTIE", "MEIE", "MSIP", "MTIP", "MEIP",
})

LEGACY_EXPECT_RE = re.compile(r"^<!--\s*expect-symbol:\s*(.+?)\s*-->$")
BOOK_GATE_RE = re.compile(
    r"^<!--\s*book-gate:\s*"
    r"(allow-long-slice|allow-wide-fence|allow-wide-mermaid|allow-ascii-fence|allow-multi-sentence-line|allow-enumerative-prose|allow-long-sentence|allow-long-chapter)"
    r"\s*\(([^)]*)\s*\)\s*-->$"
)
TEMPLATE_V1_RE = re.compile(r"^<!--\s*chapter-template:\s*v1\s*-->$")
BARE_PROSE_LINE_RE = re.compile(
    r"\blines?\s+`?\d+\b(?:\s*[–-]\s*\d+\b)?(?!\s*(?:V|mV|kV|A|mA|W|mW|Hz|kHz|MHz|GHz|Ω|ohm|ohms|mm|cm|m|ms|us|µs|ns|bit|bits|byte|bytes)\b)",
    re.IGNORECASE,
)
INLINE_CODE_RE = re.compile(r"(`+)((?:\\.|.)*?)\1")
MERMAID_LR_RE = re.compile(r"^(?:flowchart|graph)\s+LR\b")
MERMAID_ARROW_RE = re.compile(r"-->|---|-\.->|==>")
HTML_ENTITY_RE = re.compile(r"&(?:[A-Za-z][A-Za-z0-9]+|#[0-9]+|#x[0-9A-Fa-f]+);")
SEQ_MSG_SEMI_RE = re.compile(r"^[^\n:]+(?:->|--?>|->>|-->>|-x|--x|-\)|--\))[^\n:]*:.*;")
HEADING_RE = re.compile(r"^(#{2,4})\s+(.+)$")
PRACTICE_HEADING_RE = re.compile(
    r"^(?:(?:Graded|Engineering|Review|Practice|Chapter)\s+)*(?:Exercises?|Problems?|Problem\s+Set)(?:\s+\d+(?:\.\d+)?)?$",
    re.IGNORECASE,
)
MATH_PAREN_TOKEN_RE = re.compile(r"\b(?:SE|SO|GL|SL|O|Theta|Omega)\([A-Za-z0-9,\s+]+\)")
EXAMPLE_SUBHEADING_RE = re.compile(r"^Examples?\b", re.IGNORECASE)
DRILL_SUBHEADING_RE = re.compile(r"^(?:Exercises?|Problems?)\b", re.IGNORECASE)
SECTION_NUM_PREFIX_RE = re.compile(r"^\d+(?:\.\d+)*\.?\s+")
CHAPTER_PREFIX_RE = re.compile(r"^Chapter\s+\d+:?\s+", re.IGNORECASE)
CHAPTER_BANNER_NOISE_RE = re.compile(
    r"\b(?:Reading Time|Interactive Figures|Primary Modules)\b|\*\*Part\s+[IVX]+:",
    re.IGNORECASE,
)
HTML_TAG_LINE_RE = re.compile(r"^<!--.*-->$|^</?[A-Za-z][^>]*>(?:.*</[A-Za-z][^>]*>)?$")
LIST_OPEN_RE = re.compile(r"^(?:[-*+]|\d+[.)])\s+")
LIST_LEAD_BOLD_RE = re.compile(r"^(?:\s*(?:[-*+]|\d+[.)])\s+)\*\*([^*]+)\*\*")
BOLD_SPAN_RE = re.compile(r"\*\*([^*\n]+)\*\*")
DETACHED_TERM_DEF_RE = re.compile(r"—[^—\n]{3,120}\(\*\*[^*]+\*\*\)")
TEX_IN_CODE_RE = re.compile(r"[_^]\{[^`]+\}")
COMMA_NUM_IN_CODE_RE = re.compile(r"(?<![A-Za-z0-9_\"'])[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?(?![A-Za-z0-9_\"'])")
BACKTICK_NUM_HYPHEN_RE = re.compile(r"`\d+`-(?:bit|byte|entry|wire|cycle|stage)\b")
BACKTICK_UNIT_RE = re.compile(r"`\d+(?:[.,]\d+)*\s+(?:MHz|kHz|GHz|Hz|ms|µs|us|ns|KB|MB|GB|W)`")
BACKTICK_COUNT_NOUN_RE = re.compile(
    r"`(?:[2-9]|\d{2,})`\s+(?:wires?|bits?|bytes?|patterns?|registers?|entries|lanes?|joints?|legs?|motors?|weights?|words?|slots?|pages?)\b"
)
ABBREV_RE = re.compile(r"\b(?:e\.g|i\.e|vs|cf|etc|approx|ca|Dr|Prof|Sec|Ch|Fig|Eq|No)\.", re.IGNORECASE)
MULTI_SENTENCE_RE = re.compile(r"[.!?](?:['\")\]*]+)?\s+[A-Z\"`*($]")
ABRUPT_IMPERATIVE_RE = re.compile(r"^(?:Trace|Examine|Inspect|Click|Play with|Experiment with)\b")
CONVERSATIONAL_CRUTCH_RE = re.compile(r"\b(?:Wait:\s+why|Hold on:|Wait a second:)", re.IGNORECASE)
DATASHEET_SHORTHAND_RE = re.compile(r"imm\[[^\]]*\|[^\]]*\]|\[\d+\|imm|\[[\d.]+\|[\d.]+\]")
COORDINATE_BIT_RE = re.compile(r"\bBits?\s+\d+(?:\.\.\d+)?\b")
STEP_ID_PROSE_RE = re.compile(r"\b(?:brain|drive|power|limb|walker|sight)-\d{2}\b")
VOLATILE_STATS_RE = re.compile(r"\b\d+/\d+\s+(?:suites?|tests?)\b|\bin\s+\d+(?:\.\d+)?\s*s\b", re.IGNORECASE)
WIDGET_POST_CAPTION_RE = re.compile(r"^(?:Toggling|Switching|Clicking|Dragging|The\s+\w+\s+above)\b.*\babove\b", re.IGNORECASE)
RULE_ID_BULLET_RE = re.compile(r"^\*\*([A-Z]{2}-\d{2})\b")
SVG_STATIC_FONT_RE = re.compile(r'(?<!:)font-size="([0-9]+(?:\.[0-9]+)?)"')
SVG_DYNAMIC_FONT_RE = re.compile(r':font-size="([^"]+)"')
QUOTED_NUM_RE = re.compile(r"""['"]([0-9]+(?:\.[0-9]+)?)['"]""")
SVG_FONT_PRAGMA_RE = re.compile(r"allow-small-svg-font\s*\(([^)]*)\)")


def _load_notation_config(root_dir: Path) -> tuple[frozenset[str], tuple[str, ...]]:
    """Parse `prose_terms` and math `avoid` aliases from `docs/notation.yaml` with stdlib only."""
    notation_path = root_dir / "docs" / "notation.yaml"
    if not notation_path.is_file():
        return DEFAULT_PROSE_NON_CODE_TERMS, ()
    terms: list[str] = []
    avoid: list[str] = []
    mode: str | None = None
    for raw in notation_path.read_text(encoding="utf-8").splitlines():
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped == "prose_terms:":
            mode = "terms"
            continue
        if stripped == "avoid:":
            mode = "avoid"
            continue
        if re.match(r"^[a-z_]+:", stripped) and not raw.startswith("      "):
            mode = None
            continue
        if stripped.startswith("- "):
            val = stripped[2:].strip().strip('"').strip("'").replace("\\\\", "\\")
            if mode == "terms":
                terms.append(val)
            elif mode == "avoid":
                avoid.append(val)
    return (frozenset(terms) if terms else DEFAULT_PROSE_NON_CODE_TERMS), tuple(avoid)


def _load_chapter_packs(root_dir: Path, rel_chap: Path) -> set[str]:
    """Return `review_packs` declared for `rel_chap` in `roadmap.yaml` (defaults `{'digital_hw'}` if unmapped)."""
    roadmap_path = root_dir / "roadmap.yaml"
    if not roadmap_path.is_file() or len(rel_chap.parts) < 4:
        return {"digital_hw"}
    target_sys = rel_chap.parts[1]
    target_slug = rel_chap.stem
    packs_by_key = {
        (c.system, c.slug): set(c.review_packs)
        for c in parse_roadmap_book_chapters(roadmap_path)
        if c.system and c.slug
    }
    return packs_by_key.get((target_sys, target_slug), {"digital_hw"})


@dataclass
class MermaidBlock:
    """Parsed Mermaid diagram header line number, header text, and body lines."""

    header_line: int
    header_text: str
    body_lines: list[tuple[int, str]]


@dataclass
class FenceBlock:
    """Active fenced block metadata accumulated between opening and closing delimiters."""

    open_line: int
    lang: str
    allow_wide_fence: bool
    allow_wide_mermaid: bool
    allow_ascii_fence: bool
    lines: list[tuple[int, str]] = field(default_factory=list)


class ChapterValidationResult(NamedTuple):
    """Summary returned by `validate_chapters` across all textbook chapters."""

    errors: list[str]
    chapter_count: int
    anchor_count: int


class SkillValidationResult(NamedTuple):
    """Summary returned by `validate_skills` across `.agents/skills/*/SKILL.md`."""

    errors: list[str]
    skill_count: int


def _append_unique(errors: list[str], msg: str) -> None:
    """Append `msg` to `errors` only if an identical diagnostic is not already recorded."""
    if msg not in errors:
        errors.append(msg)


def _read_lines_cached(path: Path, cache: dict[Path, list[str]]) -> list[str]:
    """Read and cache UTF-8 lines for `path`."""
    resolved = path.resolve()
    if resolved not in cache:
        cache[resolved] = resolved.read_text(encoding="utf-8").splitlines()
    return cache[resolved]


def _strip_inline_code_and_math(line: str) -> str:
    """Remove inline code spans and unescaped `$...$` math spans before checking tildes."""
    without_code = INLINE_CODE_RE.sub("", line)
    return INLINE_MATH_RE.sub("", without_code)


def _check_transclusion_bounds_and_width(
    src_lines: list[str],
    exp_s: int,
    exp_e: int,
    target_path: Path,
    rel_chap: Path,
    idx: int,
    allow_long_slice: bool,
    allow_wide_fence: bool,
    errors: list[str],
) -> None:
    """Enforce the 25-line slice cap and 100-column fence width on one resolved transclusion."""
    # Large inline code dumps encourage prose paraphrase anti-patterns; force inline comments + short slices.
    if exp_e - exp_s + 1 > MAX_TRANSCLUSION_LINES and not allow_long_slice:
        _append_unique(
            errors,
            f"[{rel_chap}:{idx}] Transclusion spans {exp_e - exp_s + 1} lines (limit {MAX_TRANSCLUSION_LINES}); "
            "move mechanics to inline source comments or add '<!-- book-gate: allow-long-slice (<reason>) -->'",
        )
    if allow_wide_fence:
        return
    for offset, src_raw in enumerate(src_lines[exp_s - 1 : exp_e], start=exp_s):
        if len(src_raw) > MAX_CODE_FENCE_COLS:
            _append_unique(
                errors,
                f"[{rel_chap}:{idx}] Transcluded line {target_path.name}:{offset} is {len(src_raw)} chars "
                f"(limit {MAX_CODE_FENCE_COLS}); wrap source comment/code or add '<!-- book-gate: allow-wide-fence (<reason>) -->'",
            )
            break


def _validate_transclusion(
    raw_line: str,
    idx: int,
    rel_chap: Path,
    chap_path: Path,
    root_dir: Path,
    pending_anchor: tuple[int, str] | None,
    allow_long_slice: bool,
    allow_wide_fence: bool,
    file_cache: dict[Path, list[str]],
    errors: list[str],
) -> bool:
    """Validate one `<<<` transclusion against its `book-sync` anchor, length cap, and column width."""
    tr_match = TRANSCLUDE_RE.match(raw_line.strip())
    if not tr_match:
        return False

    raw_target, start_s, end_s = tr_match.groups()
    target_path = resolve_target_file(chap_path.parent, root_dir, raw_target)
    if target_path is None:
        _append_unique(errors, f"[{rel_chap}:{idx}] Transclusion escapes repository root: '{raw_target}'")
        return True
    if not target_path.exists() or not target_path.is_file():
        _append_unique(errors, f"[{rel_chap}:{idx}] Transcluded file does not exist: '{raw_target}'")
        return True

    src_lines = _read_lines_cached(target_path, file_cache)
    if start_s is not None:
        s_ln = int(start_s)
        e_ln = int(end_s) if end_s is not None else s_ln
        if not (1 <= s_ln <= e_ln <= len(src_lines)):
            _append_unique(
                errors,
                f"[{rel_chap}:{idx}] Out-of-bounds transclusion #L{s_ln}-L{e_ln} "
                f"for '{raw_target}' ({len(src_lines)} lines)",
            )
            return True

    if pending_anchor is None:
        _append_unique(
            errors,
            f"[{rel_chap}:{idx}] Missing '<!-- book-sync: <anchor> -->' before transclusion '{raw_target}'",
        )
        return True

    _, spec = pending_anchor
    try:
        exp_s, exp_e = resolve_anchor(target_path, spec)
    except AnchorError as exc:
        _append_unique(errors, f"[{rel_chap}:{idx}] {exc}")
        return True

    exp_frag = format_line_fragment(exp_s, exp_e)
    actual_frag = format_line_fragment(int(start_s), int(end_s or start_s)) if start_s else ""
    if actual_frag != exp_frag:
        _append_unique(
            errors,
            f"[{rel_chap}:{idx}] Transclusion drift for '{spec}': got '{actual_frag}', expected '{exp_frag}'",
        )
    _check_transclusion_bounds_and_width(
        src_lines, exp_s, exp_e, target_path, rel_chap, idx, allow_long_slice, allow_wide_fence, errors
    )
    return True


def _validate_line_fragment_link(
    label: str,
    href: str,
    frag: str,
    title: str | None,
    target_path: Path,
    rel_chap: Path,
    idx: int,
    file_cache: dict[Path, list[str]],
    errors: list[str],
) -> None:
    """Validate `#L...` bounds, required symbol/anchor metadata, and anchor range match for one link."""
    ln_m = LINE_FRAG_RE.match(frag)
    if not ln_m:
        return
    s_ln = int(ln_m.group(1))
    e_ln = int(ln_m.group(2)) if ln_m.group(2) else s_ln
    src_lines = _read_lines_cached(target_path, file_cache)
    if not (1 <= s_ln <= e_ln <= len(src_lines)):
        _append_unique(
            errors,
            f"[{rel_chap}:{idx}] Out-of-bounds line citation '{href}' ({len(src_lines)} lines)",
        )
        return
    spec = parse_anchor_title(title) or infer_implicit_symbol(label)
    if spec is None:
        _append_unique(
            errors,
            f"[{rel_chap}:{idx}] Unanchored #L link '{href}' (add symbol label or '\"anchor: <spec>\"' title)",
        )
        return
    try:
        exp_s, exp_e = resolve_anchor(target_path, spec)
    except AnchorError as exc:
        _append_unique(errors, f"[{rel_chap}:{idx}] {exc}")
        return
    if (s_ln, e_ln) != (exp_s, exp_e):
        _append_unique(
            errors,
            f"[{rel_chap}:{idx}] Line link drift for '{spec}': got '#{frag}', expected '{format_line_fragment(exp_s, exp_e)}'",
        )


def _validate_markdown_links(
    raw_line: str,
    idx: int,
    rel_chap: Path,
    chap_path: Path,
    root_dir: Path,
    file_cache: dict[Path, list[str]],
    errors: list[str],
) -> int:
    """Validate relative Markdown file links, `#L...` ranges, and anchor metadata."""
    count = 0
    for match in MD_LINK_RE.finditer(raw_line):
        if is_inside_outer_backticks(raw_line, match.start()):
            continue
        label, href, title = match.groups()
        if href.startswith(("http://", "https://", "mailto:", "#", "/")):
            continue
        file_part, _, frag = href.partition("#")
        target_path = resolve_target_file(chap_path.parent, root_dir, file_part)
        if target_path is None:
            _append_unique(errors, f"[{rel_chap}:{idx}] Path escapes repository root: '{href}'")
            continue
        if not target_path.exists():
            _append_unique(errors, f"[{rel_chap}:{idx}] Broken relative link target '{href}'")
            continue
        count += 1
        if frag and target_path.is_file():
            _validate_line_fragment_link(label, href, frag, title, target_path, rel_chap, idx, file_cache, errors)
    return count


def _check_prose_hygiene(
    raw_line: str,
    idx: int,
    rel_chap: Path,
    errors: list[str],
    allow_enum: bool = False,
    is_digital_hw: bool = True,
    strict_v1: bool = False,
) -> None:
    """Reject GFM strikethrough, bare prose line numbers, crutches, and pack-scoped bit-slice walls."""
    prose_only = _strip_inline_code_and_math(raw_line)
    if prose_only.count("~") >= 2 and "~~" not in prose_only:
        _append_unique(
            errors,
            f"[{rel_chap}:{idx}] Multiple '~' in prose triggers GFM strikethrough; "
            "use 'about'/'roughly' or wrap in backticks",
        )
    if m := CONVERSATIONAL_CRUTCH_RE.search(prose_only):
        _append_unique(
            errors,
            f"[{rel_chap}:{idx}] Conversational crutch '{m.group(0)}'; state the technical motivation directly",
        )
    if is_digital_hw:
        if m := DATASHEET_SHORTHAND_RE.search(raw_line):
            _append_unique(
                errors,
                f"[{rel_chap}:{idx}] Cryptic bit-slice shorthand '{m.group(0)}'; use explicit 'Bits A..B' labels",
            )
        if not allow_enum and not raw_line.lstrip().startswith("|"):
            coord_hits = COORDINATE_BIT_RE.findall(prose_only)
            if len(coord_hits) > MAX_PROSE_COORDINATE_REFS:
                _append_unique(
                    errors,
                    f"[{rel_chap}:{idx}] Coordinate-recitation prose wall ({len(coord_hits)} 'Bits ...' refs); "
                    "present bit-slice maps in a Markdown table (or add '<!-- book-gate: allow-enumerative-prose (<reason>) -->')",
                )
    if strict_v1:
        if m := STEP_ID_PROSE_RE.search(raw_line):
            _append_unique(
                errors,
                f"[{rel_chap}:{idx}] Internal roadmap step ID '{m.group(0)}' leaked into reader prose",
            )
        if m := VOLATILE_STATS_RE.search(prose_only):
            _append_unique(
                errors,
                f"[{rel_chap}:{idx}] Volatile run metric '{m.group(0)}' in prose; describe invariants instead",
            )

    without_links = MD_LINK_RE.sub("", raw_line)
    without_comments = re.sub(r"<!--.*?-->", "", without_links)
    without_math = INLINE_MATH_RE.sub("", without_comments)
    if m := BARE_PROSE_LINE_RE.search(without_math):
        _append_unique(
            errors,
            f"[{rel_chap}:{idx}] Unanchored prose line number '{m.group(0).strip()}'; "
            "name the construct directly or use an anchored code link",
        )


def _check_section_heading_rules(
    rel_chap: Path, idx: int, hashes: str, body: str, core: str, errors: list[str]
) -> None:
    """Enforce punctuation, word-count, backtick, and anti-drill rules on `##`/`###`/`####` headings."""
    if hashes in ("##", "###", "####") and EXAMPLE_SUBHEADING_RE.match(core):
        _append_unique(
            errors,
            f"[{rel_chap}:{idx}] Standalone example heading '{body}' is banned; "
            "weave concrete numbers naturally into section prose",
        )
    if ":" in core:
        _append_unique(
            errors,
            f"[{rel_chap}:{idx}] Section heading '{body}' contains ':'; "
            "use a single direct topic phrase without 'Hook: Subtitle' colons",
        )
    if "&" in core:
        _append_unique(
            errors,
            f"[{rel_chap}:{idx}] Section heading '{body}' uses '&'; write 'and' or focus on the primary topic",
        )
    paren_check = MATH_PAREN_TOKEN_RE.sub("MATH", core)
    if "(" in paren_check or ")" in paren_check:
        _append_unique(
            errors,
            f"[{rel_chap}:{idx}] Section heading '{body}' contains parenthetical clutter; "
            "move symbols and details into prose",
        )
    if "`" in core:
        _append_unique(
            errors,
            f"[{rel_chap}:{idx}] Section heading '{body}' wraps words in backticks; use plain English in headings",
        )
    if len(core.split()) > MAX_SECTION_HEADING_WORDS:
        _append_unique(
            errors,
            f"[{rel_chap}:{idx}] Section heading '{core}' exceeds {MAX_SECTION_HEADING_WORDS} words "
            f"({len(core.split())}); tighten to the primary topic",
        )
    if hashes == "##" and core.lower() != "check your understanding" and PRACTICE_HEADING_RE.match(core):
        _append_unique(
            errors,
            f"[{rel_chap}:{idx}] Problem/exercise section heading '{body}' is banned; "
            "use '## Check Your Understanding' or weave calculations into prose",
        )
    if hashes in ("###", "####") and DRILL_SUBHEADING_RE.match(core):
        _append_unique(
            errors,
            f"[{rel_chap}:{idx}] Quiz/problem drill '{body}' is banned; "
            "weave concrete calculations naturally into section prose instead",
        )


def _validate_heading_style(
    rel_chap: Path, idx: int, stripped: str, state: _ChapterScanState, errors: list[str]
) -> bool:
    """Validate `#`/`##`/`###` conciseness and punctuation, updating `state` and returning True on headings."""
    if h1_m := H1_HEADING_RE.match(stripped):
        state.seen_h1 = True
        state.seen_h1_prose = False
        core = CHAPTER_PREFIX_RE.sub("", h1_m.group(1).strip()).strip()
        if len(core.split()) > MAX_CHAPTER_TITLE_WORDS or any(ch in core for ch in ("&", ":", ",")):
            _append_unique(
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
            _append_unique(
                errors,
                f"[{rel_chap}:{idx}] Chapter jumps straight from H1 into '{body}' without introductory prose",
            )
        state.seen_h2 = True
    core = SECTION_NUM_PREFIX_RE.sub("", body).strip()
    _check_section_heading_rules(rel_chap, idx, hashes, body, core, errors)
    state.pending_heading = (idx, body)
    return True


def _check_frontmatter_banner(
    rel_chap: Path, idx: int, stripped: str, state: _ChapterScanState, errors: list[str]
) -> None:
    """Ban front-matter metadata blockquotes, reading-time tags, and figure inventories before first `##`."""
    if state.seen_h2 or not stripped:
        return
    if stripped.startswith(">"):
        _append_unique(
            errors,
            f"[{rel_chap}:{idx}] Front-matter blockquote banner before first '##' section is banned; "
            "open directly with introductory prose",
        )
    elif not HTML_TAG_LINE_RE.match(stripped):
        state.seen_h1_prose = True
    if m := CHAPTER_BANNER_NOISE_RE.search(stripped):
        _append_unique(
            errors,
            f"[{rel_chap}:{idx}] Front-matter metadata/TOC/figure inventory ('{m.group(0)}') is banned; "
            "let the sidebar TOC speak for itself",
        )


def _check_backtick_hygiene(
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
    for match in INLINE_CODE_RE.finditer(raw_line):
        code_txt = match.group(2).strip()
        if code_txt in prose_terms:
            _append_unique(
                errors,
                f"[{rel_chap}:{idx}] Non-code acronym or proper noun '`{code_txt}`' wrapped in backticks; "
                "reserve backticks for literal code identifiers, instructions, and paths",
            )
        if not code_txt.startswith(('f"', "f'", 'F"', "F'")) and TEX_IN_CODE_RE.search(code_txt):
            _append_unique(
                errors,
                f"[{rel_chap}:{idx}] Raw LaTeX subscript/superscript inside backticks '`{code_txt}`'; "
                "render math with '$...$' instead of code font",
            )
        if cm := COMMA_NUM_IN_CODE_RE.search(code_txt):
            _append_unique(
                errors,
                f"[{rel_chap}:{idx}] Comma-formatted prose number '{cm.group(0)}' inside backticks '`{code_txt}`'; "
                "use plain prose numbers or Python '_' digit separators",
            )
    without_math = INLINE_MATH_RE.sub("", raw_line)
    for pat in (BACKTICK_NUM_HYPHEN_RE, BACKTICK_UNIT_RE, BACKTICK_COUNT_NOUN_RE):
        if m := pat.search(without_math):
            _append_unique(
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
                    _append_unique(errors if strict_v1 else (warnings if warnings is not None else errors), msg)


def _check_bold_and_term_adjacency(raw_line: str, idx: int, rel_chap: Path, errors: list[str]) -> None:
    """Require `( **term** )` immediately adjacent to its noun phrase and cap rhetorical bold spans."""
    code_masked = INLINE_MATH_RE.sub("MATH", INLINE_CODE_RE.sub("CODE", raw_line))
    if m := DETACHED_TERM_DEF_RE.search(code_masked):
        _append_unique(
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
            _append_unique(
                errors,
                f"[{rel_chap}:{idx}] Overlong bold phrase '**{span}**' ({len(span.split())} words > "
                f"{MAX_PROSE_BOLD_WORDS}); reserve boldface for defined technical terms",
            )


def _check_semantic_line_breaks(
    raw_line: str, idx: int, rel_chap: Path, allow_multi: bool, errors: list[str]
) -> None:
    """Enforce one sentence per Markdown prose line without trailing two-space hard `<br>` breaks."""
    if raw_line.endswith("  "):
        _append_unique(
            errors,
            f"[{rel_chap}:{idx}] Trailing two-space hard '<br>' break; "
            "use single-newline semantic line breaks (one sentence per line)",
        )
    stripped = raw_line.strip()
    if allow_multi or not stripped or stripped.startswith(("#", "|")) or HTML_TAG_LINE_RE.match(stripped):
        return
    unlinked = re.sub(r"\s*\(\[[^\]]+\]\([^)]+\)\)\s*$", "", stripped)
    unlinked = MD_LINK_RE.sub(lambda m: m.group(1), unlinked)
    masked = INLINE_MATH_RE.sub("MATH", INLINE_CODE_RE.sub("CODE", unlinked))
    masked = BLOCKQUOTE_PREFIX_RE.sub("", masked)
    masked = LIST_OPEN_RE.sub("", masked)
    masked = ABBREV_RE.sub("ABBR", masked)
    if MULTI_SENTENCE_RE.search(masked):
        _append_unique(
            errors,
            f"[{rel_chap}:{idx}] Multiple sentences on one Markdown line; "
            "break prose into one sentence per line for clean PR review",
        )


def _check_sentence_length(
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
        _append_unique(
            errors,
            f"[{rel_chap}:{idx}] Prose sentence has {words} words (limit {MAX_SENTENCE_WORDS}); "
            "split into shorter sentences (or add '<!-- book-gate: allow-long-sentence (<reason>) -->')",
        )
    elif words > SOFT_SENTENCE_WORDS and warnings is not None:
        _append_unique(
            warnings,
            f"[{rel_chap}:{idx}] Prose sentence has {words} words (soft target {SOFT_SENTENCE_WORDS}); "
            "consider splitting for textbook clarity",
        )



def _mermaid_header_and_body(non_empty: list[tuple[int, str]]) -> MermaidBlock | None:
    """Return `MermaidBlock` skipping YAML frontmatter and `%%` comments, or None if empty."""
    in_yaml = False
    for idx, (ln_no, txt) in enumerate(non_empty):
        if in_yaml:
            if txt == "---":
                in_yaml = False
            continue
        if txt == "---":
            in_yaml = True
            continue
        if txt.startswith("%%"):
            continue
        return MermaidBlock(header_line=ln_no, header_text=txt, body_lines=non_empty[idx + 1 :])
    return None


def _validate_mermaid_block(
    rel_chap: Path, block: FenceBlock, errors: list[str]
) -> None:
    """Validate Mermaid topology (`flowchart TD` vs wide `LR`) and `sequenceDiagram` semicolons."""
    non_empty = [(ln_no, txt.strip()) for ln_no, txt in block.lines if txt.strip()]
    parsed = _mermaid_header_and_body(non_empty)
    if parsed is None:
        return
    arrows = sum(len(MERMAID_ARROW_RE.findall(txt)) for _, txt in parsed.body_lines if not txt.startswith("%%"))
    if MERMAID_LR_RE.match(parsed.header_text) and arrows >= MAX_MERMAID_LR_EDGES and not block.allow_wide_mermaid:
        _append_unique(
            errors,
            f"[{rel_chap}:{parsed.header_line}] Wide horizontal Mermaid diagram ({arrows} edges) shrinks in VitePress; "
            "use 'flowchart TD' or add '<!-- book-gate: allow-wide-mermaid (<reason>) -->'",
        )
    if parsed.header_text.startswith("sequenceDiagram"):
        for ln_no, txt in parsed.body_lines:
            if txt.startswith("%%"):
                continue
            if SEQ_MSG_SEMI_RE.match(HTML_ENTITY_RE.sub("", txt)):
                _append_unique(
                    errors,
                    f"[{rel_chap}:{ln_no}] Semicolon ';' inside Mermaid sequenceDiagram message triggers parse failure",
                )


def _validate_fenced_block(rel_chap: Path, block: FenceBlock, errors: list[str]) -> None:
    """Enforce zero raw ASCII-art fences, column width caps, and readable Mermaid topology."""
    norm_lang = block.lang.strip().split()[0].lower() if block.lang.strip() else ""
    if norm_lang == "mermaid":
        _validate_mermaid_block(rel_chap, block, errors)

    is_ascii = norm_lang in ASCII_FENCE_LANGS
    if is_ascii and not block.allow_ascii_fence:
        _append_unique(
            errors,
            f"[{rel_chap}:{block.open_line}] Raw ASCII/text diagram fence ('{norm_lang or 'unlabelled'}') banned; "
            "use a Vue widget or Mermaid figure (or add '<!-- book-gate: allow-ascii-fence (<reason>) -->')",
        )
    for ln_no, raw in block.lines:
        if m := DATASHEET_SHORTHAND_RE.search(raw):
            _append_unique(
                errors,
                f"[{rel_chap}:{ln_no}] Cryptic bit-slice shorthand '{m.group(0)}'; use explicit 'Bits A..B' labels",
            )
    if block.allow_wide_fence:
        return
    max_cols = MAX_ASCII_FENCE_COLS if is_ascii else MAX_CODE_FENCE_COLS
    for ln_no, raw in block.lines:
        if len(raw) > max_cols:
            _append_unique(
                errors,
                f"[{rel_chap}:{ln_no}] Fenced line is {len(raw)} chars (limit {max_cols} for '{norm_lang or 'ascii'}'); "
                "wrap text or add '<!-- book-gate: allow-wide-fence (<reason>) -->'",
            )
            break


def _flush_unused_anchor(
    rel_chap: Path, pending_anchor: tuple[int, str] | None, errors: list[str]
) -> None:
    """Report any unconsumed `book-sync` directive that did not immediately precede `<<<`."""
    if pending_anchor is not None:
        _append_unique(
            errors,
            f"[{rel_chap}:{pending_anchor[0]}] Unused book-sync directive '{pending_anchor[1]}' "
            "(must immediately precede a '<<<' transclusion)",
        )


def _flush_unused_gates(
    rel_chap: Path, pending_gates: dict[str, tuple[int, str]], keep_slice: bool, errors: list[str]
) -> None:
    """Report and clear unused `book-gate` directives before unrelated chapter content."""
    for kind in list(pending_gates):
        if keep_slice and kind in ("allow-long-slice", "allow-wide-fence"):
            continue
        gate_ln, _ = pending_gates.pop(kind)
        _append_unique(
            errors,
            f"[{rel_chap}:{gate_ln}] Unused book-gate directive '{kind}' (must immediately precede target block)",
        )


def _handle_fence_transition(
    rel_chap: Path,
    line_num: int,
    stripped: str,
    prev_fence: tuple[str, int] | None,
    fence_meta: FenceBlock | None,
    pending_gates: dict[str, tuple[int, str]],
    errors: list[str],
) -> FenceBlock | None:
    """Manage fence metadata on open and validate accumulated block contents on close."""
    if prev_fence is None:
        fm = FENCE_OPEN_RE.match(stripped)
        lang = fm.group(2).strip() if fm else ""
        allow_wf = pending_gates.pop("allow-wide-fence", None) is not None
        allow_wm = pending_gates.pop("allow-wide-mermaid", None) is not None
        allow_af = pending_gates.pop("allow-ascii-fence", None) is not None
        _flush_unused_gates(rel_chap, pending_gates, keep_slice=False, errors=errors)
        return FenceBlock(line_num, lang, allow_wf, allow_wm, allow_af)
    if fence_meta is not None:
        _validate_fenced_block(rel_chap, fence_meta, errors)
    return None


def _check_heading_opening(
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
        _append_unique(
            errors,
            f"[{rel_chap}:{h_ln}] Heading '{h_txt}' jumps straight into a code/diagram block without an intro sentence",
        )
    elif VUE_TAG_RE.match(stripped):
        _append_unique(
            errors,
            f"[{rel_chap}:{h_ln}] Heading '{h_txt}' jumps straight into a Vue widget without an intro sentence",
        )
    elif stripped.startswith("<<<"):
        _append_unique(
            errors,
            f"[{rel_chap}:{h_ln}] Heading '{h_txt}' jumps straight into a code transclusion without an intro sentence",
        )
    elif stripped.startswith("|") or LIST_OPEN_RE.match(stripped) or stripped.startswith("$$"):
        _append_unique(
            errors,
            f"[{rel_chap}:{h_ln}] Heading '{h_txt}' jumps straight into a list/table/equation without an intro sentence",
        )
    elif m := ABRUPT_IMPERATIVE_RE.match(stripped):
        _append_unique(
            errors,
            f"[{rel_chap}:{h_ln}] Heading '{h_txt}' opens abruptly with '{m.group(0)}...'; add a conceptual bridge first",
        )
    return None


def _load_checked_chapter_text(
    resolved_chap: Path, resolved_root: Path, rel_chap: Path, errors: list[str]
) -> str:
    """Read chapter text and record any `sync_book` drift errors."""
    orig_text = resolved_chap.read_text(encoding="utf-8")
    synced_text, sync_errs = sync_chapter_text(resolved_chap, resolved_root)
    for err in sync_errs:
        _append_unique(errors, err)
    if not sync_errs and synced_text != orig_text:
        _append_unique(errors, f"[{rel_chap}] Line references or badge out of sync (run 'python3 scripts/sync_book.py')")
    return orig_text


@dataclass
class _ChapterScanState:
    """Mutable per-chapter parser state tracked across lines during validation."""

    active_fence: tuple[str, int] | None = None
    fence_meta: FenceBlock | None = None
    in_math: bool = False
    seen_h1: bool = False
    seen_h1_prose: bool = False
    seen_h2: bool = False
    pending_anchor: tuple[int, str] | None = None
    pending_heading: tuple[int, str] | None = None
    anchor_count: int = 0
    pending_gates: dict[str, tuple[int, str]] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


def _process_chapter_directive(
    rel_chap: Path,
    idx: int,
    stripped: str,
    state: _ChapterScanState,
    errors: list[str],
) -> bool:
    """Handle `book-gate`, legacy `expect-symbol`, and `book-sync` HTML directives; return True if consumed."""
    if gate_m := BOOK_GATE_RE.match(stripped):
        gate_kind = gate_m.group(1)
        reason = gate_m.group(2).strip()
        if not reason:
            _append_unique(errors, f"[{rel_chap}:{idx}] Empty reason inside book-gate directive")
        else:
            if gate_kind in state.pending_gates:
                prev_ln, _ = state.pending_gates[gate_kind]
                _append_unique(
                    errors,
                    f"[{rel_chap}:{prev_ln}] Unused '{gate_kind}' directive superseded before taking effect",
                )
            state.pending_gates[gate_kind] = (idx, reason)
        return True
    if LEGACY_EXPECT_RE.match(stripped):
        _append_unique(
            errors,
            f"[{rel_chap}:{idx}] Legacy '<!-- expect-symbol: ... -->' must be upgraded to '<!-- book-sync: <anchor> -->'",
        )
        return True
    if dir_m := SYNC_DIRECTIVE_RE.match(stripped):
        _flush_unused_anchor(rel_chap, state.pending_anchor, errors)
        _flush_unused_gates(rel_chap, state.pending_gates, keep_slice=True, errors=errors)
        state.pending_anchor = (idx, dir_m.group(1))
        return True
    return False


def _validate_prose_line(
    raw_line: str,
    stripped: str,
    idx: int,
    rel_chap: Path,
    resolved_chap: Path,
    resolved_root: Path,
    state: _ChapterScanState,
    file_cache: dict[Path, list[str]],
    errors: list[str],
    *,
    prose_terms: frozenset[str] = DEFAULT_PROSE_NON_CODE_TERMS,
    avoid_math: tuple[str, ...] = (),
    is_digital_hw: bool = True,
    strict_v1: bool = False,
) -> None:
    """Validate headings, front-matter banners, links, backticks, bold spans, sentence length, and line breaks."""
    if _validate_heading_style(rel_chap, idx, stripped, state, errors):
        _flush_unused_gates(rel_chap, state.pending_gates, keep_slice=False, errors=errors)
        return

    allow_multi = bool(stripped and state.pending_gates.pop("allow-multi-sentence-line", None) is not None)
    allow_enum = bool(stripped and state.pending_gates.pop("allow-enumerative-prose", None) is not None)
    allow_long = bool(stripped and state.pending_gates.pop("allow-long-sentence", None) is not None)
    if stripped:
        _flush_unused_gates(rel_chap, state.pending_gates, keep_slice=False, errors=errors)
    _check_frontmatter_banner(rel_chap, idx, stripped, state, errors)
    state.pending_heading = _check_heading_opening(rel_chap, state.pending_heading, stripped, False, errors)
    state.anchor_count += _validate_markdown_links(
        raw_line, idx, rel_chap, resolved_chap, resolved_root, file_cache, errors
    )
    _check_prose_hygiene(
        raw_line, idx, rel_chap, errors, allow_enum=allow_enum, is_digital_hw=is_digital_hw, strict_v1=strict_v1
    )
    _check_backtick_hygiene(
        raw_line,
        idx,
        rel_chap,
        errors,
        prose_terms=prose_terms,
        avoid_math=avoid_math,
        warnings=state.warnings,
        strict_v1=strict_v1,
    )
    _check_bold_and_term_adjacency(raw_line, idx, rel_chap, errors)
    _check_semantic_line_breaks(raw_line, idx, rel_chap, allow_multi, errors)
    _check_sentence_length(raw_line, idx, rel_chap, allow_long, errors, state.warnings)


def _validate_chapter_details(lines: list[str], rel_chap: Path, errors: list[str]) -> None:
    """Ban collapsible `<details>` quiz toggles in textbook chapters."""
    active_fence: tuple[str, int] | None = None

    for idx, raw_line in enumerate(lines, start=1):
        stripped = raw_line.strip()
        active_fence, toggled = update_fence_state(stripped, active_fence)
        if toggled or active_fence is not None:
            continue
        if "<details" in stripped.lower():
            _append_unique(
                errors,
                f"[{rel_chap}:{idx}] Collapsible '<details>' quiz toggle is banned; "
                "show worked steps visibly woven into section prose instead",
            )


def _validate_no_double_hr(lines: list[str], rel_doc: Path, errors: list[str]) -> None:
    """Ban bare `---` horizontal rules immediately above `##` headings (duplicate border)."""
    split = split_yaml_frontmatter(lines)
    start_idx = split.body_start_idx if split is not None else 0
    pending_rule_idx: int | None = None

    for ml in iter_markdown_lines(lines[start_idx:], start_line=start_idx + 1):
        if ml.fence_toggled or ml.in_fence:
            pending_rule_idx = None
            continue
        stripped = ml.stripped
        if not stripped or HTML_TAG_LINE_RE.match(stripped):
            continue
        if stripped == "---":
            pending_rule_idx = ml.line_no
            continue
        if pending_rule_idx is not None and stripped.startswith("## "):
            _append_unique(
                errors,
                f"[{rel_doc}:{pending_rule_idx}] Redundant horizontal rule '---' immediately before '##' heading; "
                "VitePress headings already draw a top border",
            )
        pending_rule_idx = None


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
            if "allow-long-chapter" in stripped and BOOK_GATE_RE.match(stripped):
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


def _validate_widget_leadins(lines: list[str], rel_chap: Path, errors: list[str]) -> None:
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
            _append_unique(
                errors,
                f"[{rel_chap}:{idx}] Widget '{stripped}' must follow a prose lead-in sentence ending in ':' (SD-05)",
            )
        next_ln = next((lines[j].strip() for j in range(idx, len(lines)) if lines[j].strip()), "")
        if next_ln and WIDGET_POST_CAPTION_RE.match(next_ln):
            _append_unique(
                errors,
                f"[{rel_chap}:{idx + 1}] Post-widget caption uses 'above'; describe what to observe in the pre-widget lead-in",
            )


def _validate_template_sections(lines: list[str], rel_chap: Path, errors: list[str]) -> None:
    """Enforce `CHAPTER_TEMPLATE.md` (`v1`) objectives, `## Key Ideas`, and linked `## Check Your Understanding`."""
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

    obj_bullets = [ln for ln in pre_h2 if re.match(r"^[-*+]\s+\S+", ln)]
    if not (MIN_OBJECTIVES_BULLETS <= len(obj_bullets) <= MAX_OBJECTIVES_BULLETS):
        _append_unique(
            errors,
            f"[{rel_chap}] Template v1 requires {MIN_OBJECTIVES_BULLETS}–{MAX_OBJECTIVES_BULLETS} "
            f"learning-objective bullets before first '##', found {len(obj_bullets)}",
        )
    if "Key Ideas" not in sections:
        _append_unique(errors, f"[{rel_chap}] Template v1 requires a closing '## Key Ideas' section")
    else:
        ki_bullets = [ln for ln in sections["Key Ideas"] if re.match(r"^[-*+]\s+\S+", ln)]
        if not (MIN_KEY_IDEAS_BULLETS <= len(ki_bullets) <= MAX_KEY_IDEAS_BULLETS):
            _append_unique(
                errors,
                f"[{rel_chap}] '## Key Ideas' requires {MIN_KEY_IDEAS_BULLETS}–{MAX_KEY_IDEAS_BULLETS} bullets, "
                f"found {len(ki_bullets)}",
            )
    if "Check Your Understanding" not in sections:
        _append_unique(errors, f"[{rel_chap}] Template v1 requires '## Check Your Understanding' (SD-03)")
    else:
        cyu = [ln for ln in sections["Check Your Understanding"] if re.match(r"^\d+\.\s+\S+", ln)]
        if not (MIN_CYU_QUESTIONS <= len(cyu) <= MAX_CYU_QUESTIONS):
            _append_unique(
                errors,
                f"[{rel_chap}] '## Check Your Understanding' requires {MIN_CYU_QUESTIONS}–{MAX_CYU_QUESTIONS} "
                f"numbered questions, found {len(cyu)}",
            )
        for q in cyu:
            anchors = re.findall(r"\(#([A-Za-z0-9_-]+)\)", q)
            if not anchors or any(a not in slugs for a in anchors):
                _append_unique(errors, f"[{rel_chap}] Check Your Understanding item must link a valid '#section-slug': {q[:60]}")


def _validate_template_and_budget(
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
        _append_unique(
            errors,
            f"[{rel_chap}] Chapter has {prose_words} prose words (hard limit {MAX_CHAPTER_PROSE_WORDS}, SD-01; "
            "move reference specs to an appendix or add 'allow-long-chapter')",
        )
    elif prose_words > SOFT_CHAPTER_PROSE_WORDS and warnings is not None:
        _append_unique(
            warnings,
            f"[{rel_chap}] Chapter has {prose_words} prose words (soft target {SOFT_CHAPTER_PROSE_WORDS}, SD-01)",
        )
    if enforce_v1:
        if not has_template_v1:
            _append_unique(
                errors,
                f"[{rel_chap}] Missing required '<!-- chapter-template: v1 -->' declaration near top of chapter",
            )
        _validate_template_sections(lines, rel_chap, errors)
        _validate_widget_leadins(lines, rel_chap, errors)


def _finalize_chapter_scan(
    lines: list[str],
    rel_chap: Path,
    state: _ChapterScanState,
    errors: list[str],
    warnings: list[str] | None,
    has_template_v1: bool = False,
) -> None:
    """Flush trailing directives, validate unclosed blocks, template/budgets, and forward warnings."""
    _flush_unused_anchor(rel_chap, state.pending_anchor, errors)
    _flush_unused_gates(rel_chap, state.pending_gates, keep_slice=False, errors=errors)
    if state.active_fence is not None:
        _append_unique(errors, f"[{rel_chap}] Unclosed fenced code block at end of file")
    if state.in_math:
        _append_unique(errors, f"[{rel_chap}] Unclosed '$$' math block at end of file")
    _validate_chapter_details(lines, rel_chap, errors)
    _validate_no_double_hr(lines, rel_chap, errors)
    _validate_template_and_budget(lines, rel_chap, errors, state.warnings, has_template_v1)
    if warnings is not None:
        for msg in state.warnings:
            _append_unique(warnings, msg)


def _scan_chapter_line(
    raw_line: str,
    idx: int,
    rel_chap: Path,
    resolved_chap: Path,
    resolved_root: Path,
    state: _ChapterScanState,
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
        _flush_unused_anchor(rel_chap, state.pending_anchor, errors)
        state.pending_anchor = None
        state.pending_heading = _check_heading_opening(
            rel_chap, state.pending_heading, stripped, opened_fence=(prev_fence is None), errors=errors
        )
        state.fence_meta = _handle_fence_transition(
            rel_chap, idx, stripped, prev_fence, state.fence_meta, state.pending_gates, errors
        )
        return
    if state.active_fence is not None and state.fence_meta is not None:
        state.fence_meta.lines.append((idx, raw_line))
        return
    if stripped == "$$":
        _flush_unused_anchor(rel_chap, state.pending_anchor, errors)
        state.pending_anchor = None
        _flush_unused_gates(rel_chap, state.pending_gates, keep_slice=False, errors=errors)
        state.pending_heading = _check_heading_opening(rel_chap, state.pending_heading, stripped, False, errors)
        state.in_math = not state.in_math
        return
    if state.in_math:
        for alias in avoid_math:
            if alias in stripped:
                msg = f"[{rel_chap}:{idx}] Non-canonical notation '{alias}' violates docs/notation.yaml"
                _append_unique(errors if has_template_v1 else state.warnings, msg)
        return
    if _process_chapter_directive(rel_chap, idx, stripped, state, errors):
        return

    allow_slice = "allow-long-slice" in state.pending_gates
    allow_wide = "allow-wide-fence" in state.pending_gates
    if _validate_transclusion(
        raw_line, idx, rel_chap, resolved_chap, resolved_root, state.pending_anchor, allow_slice, allow_wide, file_cache, errors
    ):
        state.pending_heading = _check_heading_opening(rel_chap, state.pending_heading, stripped, False, errors)
        state.anchor_count += 1
        state.pending_anchor = None
        state.pending_gates.pop("allow-long-slice", None)
        state.pending_gates.pop("allow-wide-fence", None)
        _flush_unused_gates(rel_chap, state.pending_gates, keep_slice=False, errors=errors)
        return

    if state.pending_anchor is not None and stripped:
        _flush_unused_anchor(rel_chap, state.pending_anchor, errors)
        state.pending_anchor = None
    _validate_prose_line(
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
    rel_chap = resolved_chap.relative_to(resolved_root)
    orig_text = _load_checked_chapter_text(resolved_chap, resolved_root, rel_chap, errors)
    lines = orig_text.splitlines()
    has_template_v1 = any(TEMPLATE_V1_RE.match(ln.strip()) for ln in lines[:TEMPLATE_HEADER_SCAN_LINES])
    is_digital_hw = "digital_hw" in _load_chapter_packs(resolved_root, rel_chap)
    state = _ChapterScanState()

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
    prose_terms, avoid_math = _load_notation_config(resolved_root)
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
            _validate_no_double_hr(surface.read_text(encoding="utf-8").splitlines(), rel_surface, errors)
    return ChapterValidationResult(errors=errors, chapter_count=len(chapter_paths), anchor_count=anchor_count)


def _check_vue_svg_fonts(lines: list[str], rel_vue: Path, errors: list[str]) -> None:
    """Reject SVG `font-size` values below `MIN_SVG_FONT_SIZE` unless explicitly exempted with a reason."""
    template_depth = 0
    allow_small_tag = False
    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if m := DATASHEET_SHORTHAND_RE.search(line):
            _append_unique(
                errors,
                f"[{rel_vue}:{idx}] Cryptic bit-slice shorthand '{m.group(0)}'; use explicit 'Bits A..B' labels",
            )
        template_depth += len(re.findall(r"<template\b", stripped))
        is_comment = stripped.startswith("<!--") and stripped.endswith("-->")
        if pm := SVG_FONT_PRAGMA_RE.search(line):
            if pm.group(1).strip():
                allow_small_tag = True
            else:
                _append_unique(errors, f"[{rel_vue}:{idx}] Empty reason inside allow-small-svg-font pragma")
        if template_depth > 0 and not is_comment:
            candidates = [m.group(1) for m in SVG_STATIC_FONT_RE.finditer(line)]
            for dyn_m in SVG_DYNAMIC_FONT_RE.finditer(line):
                candidates.extend(qm.group(1) for qm in QUOTED_NUM_RE.finditer(dyn_m.group(1)))
            if not allow_small_tag:
                for val_str in candidates:
                    if float(val_str) < MIN_SVG_FONT_SIZE:
                        _append_unique(
                            errors,
                            f"[{rel_vue}:{idx}] SVG font-size '{val_str}' is below {MIN_SVG_FONT_SIZE}px minimum "
                            "(or add '<!-- allow-small-svg-font (<reason>) -->')",
                        )
            if ">" in stripped:
                allow_small_tag = False
        template_depth = max(0, template_depth - len(re.findall(r"</template>", stripped)))


def validate_widgets(root_dir: Path | None = None) -> list[str]:
    """Scan interactive Vue widgets for bit-slice shorthand and sub-minimum SVG font sizes."""
    resolved_root = resolve_root(root_dir, ROOT_DIR)
    comp_dir = resolved_root / VUE_COMPONENTS_REL
    if not comp_dir.is_dir():
        return []
    errors: list[str] = []
    for vue_path in sorted(comp_dir.rglob("*.vue")):
        rel_vue = vue_path.relative_to(resolved_root)
        _check_vue_svg_fonts(vue_path.read_text(encoding="utf-8").splitlines(), rel_vue, errors)
    return errors


def _validate_skill_bullets(lines: list[str], rel_path: str, errors: list[str]) -> None:
    """Enforce `<= MAX_SKILL_BULLET_WORDS` per bullet outside fenced code blocks."""
    for ml in iter_markdown_lines(lines):
        if ml.fence_toggled or ml.in_fence:
            continue
        if m := SKILL_BULLET_RE.match(ml.raw):
            words = len(m.group(1).split())
            if words > MAX_SKILL_BULLET_WORDS:
                errors.append(
                    f"[{rel_path}:{ml.line_no}] Bullet has {words} words (limit {MAX_SKILL_BULLET_WORDS}); "
                    "split monolithic rules into atomic bullets"
                )


def _validate_rubric_ids_and_budget(r_lines: list[str], rel_rubric: str, errors: list[str]) -> None:
    """Verify stable `XX-NN` rule IDs, `<= MAX_RUBRIC_RULES` cap, and zero retired-ID reuse."""
    section = ""
    active_ids: set[str] = set()
    retired_ids: set[str] = set()
    active_count = 0
    for idx, line in enumerate(r_lines, start=1):
        stripped = line.strip()
        if stripped.startswith("## "):
            section = stripped[3:].strip().lower()
            continue
        if section == "rules" and (m := SKILL_BULLET_RE.match(line)):
            active_count += 1
            rm = RULE_ID_BULLET_RE.match(m.group(1).strip())
            if not rm:
                errors.append(f"[{rel_rubric}:{idx}] Rule bullet must start with '**XX-NN ...**' stable ID")
            else:
                rid = rm.group(1)
                if rid in active_ids:
                    errors.append(f"[{rel_rubric}:{idx}] Duplicate rule ID '{rid}'")
                active_ids.add(rid)
        elif section == "retired ids" and (m := SKILL_BULLET_RE.match(line)) and (
            rm := re.match(r"^(?:\*\*)?([A-Z]{2}-\d{2})\b", m.group(1).strip())
        ):
            retired_ids.add(rm.group(1))
    if active_count > MAX_RUBRIC_RULES:
        errors.append(
            f"[{rel_rubric}] Has {active_count} active rules (limit {MAX_RUBRIC_RULES}; merge or retire a rule)"
        )
    if overlap := sorted(active_ids & retired_ids):
        errors.append(f"[{rel_rubric}] Reused retired rule ID(s): {', '.join(overlap)}")


def _validate_skill_rubrics(sdir: Path, rel_dir: Path, errors: list[str]) -> None:
    """Validate `references/rubric_*.md` line/rule budgets, stable IDs, and bullet lengths."""
    refs_dir = sdir / "references"
    if not refs_dir.is_dir():
        return
    for rubric in sorted(refs_dir.glob("rubric_*.md")):
        r_lines = rubric.read_text(encoding="utf-8").splitlines()
        rel_rubric = f"{rel_dir}/references/{rubric.name}"
        if len(r_lines) > MAX_RUBRIC_LINES:
            errors.append(
                f"[{rel_rubric}] Exceeds {MAX_RUBRIC_LINES}-line rubric budget ({len(r_lines)} lines)"
            )
        _validate_skill_bullets(r_lines, rel_rubric, errors)
        if any(ln.strip().lower() == "## rules" for ln in r_lines):
            _validate_rubric_ids_and_budget(r_lines, rel_rubric, errors)


def validate_docs_skill_refs(root_dir: Path | None = None) -> list[str]:
    """Reject stale references or broken links to retired skill names across `docs/` and `.agents/`."""
    resolved = resolve_root(root_dir, ROOT_DIR)
    errors: list[str] = []
    scan_roots = [resolved / "docs", resolved / ".agents"]
    for base in scan_roots:
        if not base.is_dir():
            continue
        for md in sorted(base.rglob("*.md")):
            rel = md.relative_to(resolved)
            if "corpus" in rel.parts:
                continue
            text = md.read_text(encoding="utf-8")
            for idx, line in enumerate(text.splitlines(), start=1):
                for retired in RETIRED_SKILL_NAMES:
                    if retired in line:
                        errors.append(f"[{rel}:{idx}] Stale reference to retired skill '{retired}'")
    return errors


def validate_skills(root_dir: Path | None = None) -> SkillValidationResult:
    """Enforce frontmatter, `<= 120`-line prompt budget, bullet caps, and calibration isolation."""
    resolved_root = resolve_root(root_dir, ROOT_DIR)
    skills_dir = resolved_root / ".agents" / "skills"
    if not skills_dir.is_dir():
        return SkillValidationResult(errors=[], skill_count=0)

    errors: list[str] = []
    skill_dirs = sorted(p for p in skills_dir.iterdir() if p.is_dir())
    for sdir in skill_dirs:
        rel_dir = sdir.relative_to(resolved_root)
        for leaked in sorted(sdir.rglob("*calibration_log*")):
            rel_leak = leaked.relative_to(resolved_root)
            errors.append(
                f"[{rel_leak}] Calibration logs must live in docs/calibration/<skill>.md, "
                "never inside .agents/skills/ (prevents registry leakage into clean-room reviewers)"
            )
        skill_md = sdir / "SKILL.md"
        if not skill_md.is_file():
            errors.append(f"[{rel_dir}] Missing SKILL.md")
            continue
        lines = skill_md.read_text(encoding="utf-8").splitlines()
        split = split_yaml_frontmatter(lines)
        if split is None:
            errors.append(f"[{rel_dir}/SKILL.md:1] Missing valid YAML frontmatter delimited by '---'")
        else:
            fm_body = "\n".join(split.frontmatter_lines)
            if not re.search(r"^name:[ \t]*\S+", fm_body, re.MULTILINE) or not re.search(
                r"^description:[ \t]*\S+", fm_body, re.MULTILINE
            ):
                errors.append(f"[{rel_dir}/SKILL.md:1] YAML frontmatter requires non-empty 'name' and 'description'")
            if "calibration_log" in fm_body:
                errors.append(
                    f"[{rel_dir}/SKILL.md:1] YAML frontmatter must not expose calibration_log.md to reviewers"
                )
        if len(lines) > MAX_SKILL_LINES:
            errors.append(
                f"[{rel_dir}/SKILL.md] Exceeds {MAX_SKILL_LINES}-line prompt budget ({len(lines)} lines); "
                "move history into docs/calibration/ or deterministic scripts"
            )
        _validate_skill_bullets(lines, f"{rel_dir}/SKILL.md", errors)
        _validate_skill_rubrics(sdir, rel_dir, errors)
        if sdir.name in REQUIRED_CALIBRATED_SKILLS:
            cal_log = resolved_root / "docs" / "calibration" / f"{sdir.name}.md"
            if not cal_log.is_file() or not cal_log.read_text(encoding="utf-8").strip():
                errors.append(f"[{rel_dir}] Missing non-empty docs/calibration/{sdir.name}.md ledger")
    return SkillValidationResult(errors=errors, skill_count=len(skill_dirs))


def validate_gemini_rules(root_dir: Path | None = None) -> list[str]:
    """Enforce `<= MAX_SKILL_BULLET_WORDS` atomic bullets inside `GEMINI.md` when present."""
    resolved_root = resolve_root(root_dir, ROOT_DIR)
    gemini_path = resolved_root / "GEMINI.md"
    if not gemini_path.is_file():
        return []
    errors: list[str] = []
    lines = gemini_path.read_text(encoding="utf-8").splitlines()
    _validate_skill_bullets(lines, "GEMINI.md", errors)
    return errors


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for textbook, widget, skill, and GEMINI rule validation."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.parse_args([] if argv is None else argv)

    warnings: list[str] = []
    result = validate_chapters(ROOT_DIR, warnings=warnings)
    errors = list(result.errors)
    errors.extend(validate_widgets(ROOT_DIR))
    skill_result = validate_skills(ROOT_DIR)
    errors.extend(skill_result.errors)
    errors.extend(validate_docs_skill_refs(ROOT_DIR))
    errors.extend(validate_gemini_rules(ROOT_DIR))
    for warn in warnings:
        print(f"WARNING: {warn}", file=sys.stderr)
    if errors:
        return print_error_list("Textbook validation FAILED:", errors)
    print(
        f"OK: Validated {result.chapter_count} textbook chapter(s), {result.anchor_count} code/file anchor(s), "
        f"and {skill_result.skill_count} skill(s) with zero drift."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
