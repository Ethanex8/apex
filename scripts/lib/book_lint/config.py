"""Shared textbook validation thresholds, regexes, data structures, and config loaders.

Purpose:
  Centralize chapter, widget, skill, and rubric lint constants, regexes, result
  records, per-chapter scan state, and `docs/notation.yaml` / `roadmap.yaml` loaders.

Usage:
  from lib.book_lint.config import ChapterScanState, ChapterValidationResult

Invariants:
  - Pure stdlib-only with zero PyYAML or third-party dependencies.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple

from lib.enums import BookGate
from lib.markdown import INLINE_CODE_SPAN_RE, INLINE_MATH_RE
from lib.roadmap_parser import parse_roadmap_book_chapters

MAX_TRANSCLUSION_LINES = 25
MAX_ASCII_FENCE_COLS = 80
MAX_CODE_FENCE_COLS = 100
MAX_SKILL_LINES = 120
MAX_RUBRIC_LINES = 100
MAX_RUBRIC_RULES = 12
MAX_SKILL_BULLET_WORDS = 50
MAX_CHAPTER_TITLE_WORDS = 6
MAX_SECTION_HEADING_WORDS = 8
MAX_PROSE_BOLD_WORDS = 6
MAX_SENTENCE_WORDS = 40
SOFT_SENTENCE_WORDS = 32
SOFT_CHAPTER_PROSE_WORDS = 6000
MAX_CHAPTER_PROSE_WORDS = 8000
MIN_SVG_FONT_SIZE = 9.5
MAX_PROSE_COORDINATE_REFS = 4
MAX_MERMAID_LR_EDGES = 4
TEMPLATE_MIN_CHAPTER_LINES = 40
TEMPLATE_HEADER_SCAN_LINES = 10
MIN_OBJECTIVES_BULLETS = 3
MAX_OBJECTIVES_BULLETS = 6
MIN_KEY_IDEAS_BULLETS = 3
MAX_KEY_IDEAS_BULLETS = 8
MIN_CYU_QUESTIONS = 3
MAX_CYU_QUESTIONS = 6
PREREQ_CALLOUT_RE = re.compile(r"^:::\s*tip\s+Prerequisites\b", re.IGNORECASE)

SKILL_BULLET_RE = re.compile(r"^\s*(?:[-*+]|\d+\.)\s+(.*)$")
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
_BOOK_GATE_ALTS = "|".join(re.escape(g.value) for g in BookGate)
BOOK_GATE_RE = re.compile(rf"^<!--\s*book-gate:\s*({_BOOK_GATE_ALTS})\s*\(([^)]*)\s*\)\s*-->$")
TEMPLATE_V1_RE = re.compile(r"^<!--\s*chapter-template:\s*v1\s*-->$")
BARE_PROSE_LINE_RE = re.compile(
    r"\blines?\s+`?\d+\b(?:\s*[–-]\s*\d+\b)?(?!\s*(?:V|mV|kV|A|mA|W|mW|Hz|kHz|MHz|GHz|Ω|ohm|ohms|mm|cm|m|ms|us|µs|ns|bit|bits|byte|bytes)\b)",
    re.IGNORECASE,
)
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


@dataclass
class ChapterScanState:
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


def append_unique(errors: list[str], msg: str) -> None:
    """Append `msg` to `errors` only if an identical diagnostic is not already recorded."""
    if msg not in errors:
        errors.append(msg)


def read_lines_cached(path: Path, cache: dict[Path, list[str]]) -> list[str]:
    """Read and cache UTF-8 lines for `path`."""
    resolved = path.resolve()
    if resolved not in cache:
        cache[resolved] = resolved.read_text(encoding="utf-8").splitlines()
    return cache[resolved]


def strip_inline_code_and_math(line: str) -> str:
    """Remove inline code spans and unescaped `$...$` math spans before checking prose tildes."""
    without_code = INLINE_CODE_SPAN_RE.sub("", line)
    return INLINE_MATH_RE.sub("", without_code)


def load_notation_config(root_dir: Path) -> tuple[frozenset[str], tuple[str, ...]]:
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


def load_chapter_packs(root_dir: Path, rel_chap: Path) -> set[str]:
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
