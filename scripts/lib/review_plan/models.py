"""Data models, constants, regexes, and Markdown formatting for `lib.review_plan`.

Purpose:
  Centralize `ReviewPlan`, `ShardSpec`, `SubagentTask`, `PriorLedger`, rubric path
  mappings, frozen prompt constants, and deterministic Markdown rendering.

Usage:
  from lib.review_plan.models import ReviewPlan, ShardSpec, format_plan_markdown

Invariants:
  - Pure stdlib-only with zero PyYAML or third-party dependencies.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from lib.paths import WRITING_RUBRIC_FILES, WRITING_RUBRICS_REL

DEFAULT_TARGET_LINES = 450
DEFAULT_OVERLAP_LINES = 50
MAX_LEDGER_ITEMS = 250
MAX_LEDGER_TOKEN_LEN = 32
DIFF_CONTEXT_LINES = 25
HEADER_CONTEXT_LINES = 60

PACK_RUBRIC_TEMPLATE = ".agents/skills/technical-writing-author/references/rubric_pack_{pack}.md"
ISOLATION_PROHIBITION = (
    "ISOLATION RULE: Do NOT read `/tmp/`, `*triage*`, `*calibration_log*`, `docs/calibration/*`, "
    "session transcripts, `git log`, or run `gh`. Evaluate strictly the files and line ranges listed below."
)
READER_IMPACT_STEP4 = (
    "4. Check every rubric rule by ID (and any active domain pack). Report only findings that would change "
    "the target reader's understanding, trust, or ability to follow; cite the rule ID. Items under "
    "'Gate-enforced' are out of scope. Report P0/P1/P2 with exact lines and fixes, or output `ZERO P0/P1/P2 DEFECTS FOUND`."
)

STRUCTURAL_EDIT_RE = re.compile(r"^(?:#{2,4}\s+|\$\$)|(?:\*\*[^*\n]{2,60}\*\*)")
SV_BLOCK_RE = re.compile(r"^\s*(?:module|function|task)\s+([A-Za-z_]\w*)\b")
C_FUNC_START_RE = re.compile(r"^(?:[A-Za-z_][\w\s\*]*?[\s\*])([A-Za-z_]\w*)\s*\([^;]*$")

RUBRIC_PATHS: dict[str, str] = {
    **{str(k): (WRITING_RUBRICS_REL / v).as_posix() for k, v in WRITING_RUBRIC_FILES.items()},
    "code_arch": ".agents/skills/code-author/references/rubric_code_arch.md",
    "code_clarity": ".agents/skills/code-author/references/rubric_code_clarity.md",
}


@dataclass
class ChapterBookContext:
    """Active domain packs, continuity docs, syllabus neighbors, and prior ledger context."""

    pack_rubrics: list[str] = field(default_factory=list)
    extra_docs: list[str] = field(default_factory=list)
    syllabus_note: str = ""
    prior_ledger_note: str = ""


@dataclass
class SectionUnit:
    """Atomic Markdown section or code-declaration block bounded by exact 1-indexed lines."""

    start_line: int
    end_line: int
    heading: str


@dataclass
class ShardSpec:
    """One overlapping review shard plus its exact widget, Mermaid, and code-slice seams."""

    index: int
    total: int
    start_line: int
    end_line: int
    overlap_prev: tuple[int, int] | None
    overlap_next: tuple[int, int] | None
    headings: list[str] = field(default_factory=list)
    widgets: list[str] = field(default_factory=list)
    transclusions: list[str] = field(default_factory=list)
    mermaids: list[str] = field(default_factory=list)


@dataclass
class PriorLedger:
    """Deterministic inventory of terms, code tokens, and math symbols before a shard."""

    headings: list[str] = field(default_factory=list)
    bold_terms: list[str] = field(default_factory=list)
    code_tokens: list[str] = field(default_factory=list)
    math_symbols: list[str] = field(default_factory=list)
    bold_overflow: int = 0
    code_overflow: int = 0
    math_overflow: int = 0


@dataclass
class SubagentTask:
    """Frozen, zero-bias subagent invocation specification."""

    role: str
    type_name: str
    rubric_path: str
    allowed_files: list[str]
    prompt: str


@dataclass
class ReviewPlan:
    """Complete sharded, global, code, and regression-check review manifest."""

    chapter: str | None
    slug: str
    total_lines: int
    base_ref: str | None
    changed_since: str | None
    scope_note: str
    code_files: list[str] = field(default_factory=list)
    shards: list[ShardSpec] = field(default_factory=list)
    tasks: list[SubagentTask] = field(default_factory=list)


@dataclass
class ShardSpan:
    """Contiguous primary line span grouped from one or more section units."""

    start_line: int
    end_line: int
    headings: list[str]


@dataclass
class DiffChangeSummary:
    """Line-level diff impact extracted since `--changed-since` for scoped re-reviews."""

    touched_lines: set[int]
    structural_change: bool
    visual_change: bool


@dataclass
class ChapterPlanBundle:
    """Compiled chapter shards, tasks, and metadata returned by chapter task builders."""

    chapter_rel: str
    slug: str
    total_lines: int
    shards: list[ShardSpec]
    tasks: list[SubagentTask]


def format_plan_markdown(plan: ReviewPlan) -> str:
    """Render `plan` as a readable Markdown manifest of shards, seams, and frozen prompts."""
    target = plan.chapter or ", ".join(plan.code_files)
    out = [
        f"# Review Plan: `{target}` ({plan.scope_note}, {len(plan.shards)} chapter shards, {len(plan.tasks)} tasks)",
        "",
        "## Shards & Seams",
    ]
    for s in plan.shards:
        out.append(
            f"- **Shard {s.index}/{s.total}** (`L{s.start_line}..L{s.end_line}`, "
            f"prev={s.overlap_prev}, next={s.overlap_next}): {len(s.widgets)} widget(s), "
            f"{len(s.mermaids)} mermaid(s), {len(s.transclusions)} code slice(s)"
        )
    if plan.code_files:
        out.append(f"- **Code Targets**: {', '.join(f'`{c}`' for c in plan.code_files)}")
    out.extend(["", "## Frozen Subagent Prompts"])
    for t in plan.tasks:
        out.extend([f"### {t.role}", f"- Rubric: `{t.rubric_path}`", "```text", t.prompt, "```", ""])
    return "\n".join(out)
