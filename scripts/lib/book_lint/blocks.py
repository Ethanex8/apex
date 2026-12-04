"""Validation helpers for textbook transclusions, anchored links, fences, and Mermaid diagrams.

Purpose:
  Enforce zero drift, `<= 25`-line transclusion caps, `<= 100`-char code width limits,
  Mermaid `flowchart TD` / semicolon guards, and valid `book-gate` / `book-sync` scoping.

Usage:
  from lib.book_lint.blocks import validate_transclusion, validate_markdown_links

Invariants:
  - Pure stdlib-only with zero PyYAML or third-party dependencies.
"""

from __future__ import annotations

from pathlib import Path

from lib.anchors import AnchorError, resolve_anchor
from lib.book_lint.config import (
    ASCII_FENCE_LANGS,
    DATASHEET_SHORTHAND_RE,
    HTML_ENTITY_RE,
    HTML_TAG_LINE_RE,
    MAX_ASCII_FENCE_COLS,
    MAX_CODE_FENCE_COLS,
    MAX_MERMAID_LR_EDGES,
    MAX_TRANSCLUSION_LINES,
    MERMAID_ARROW_RE,
    MERMAID_LR_RE,
    SEQ_MSG_SEMI_RE,
    FenceBlock,
    MermaidBlock,
    append_unique,
    read_lines_cached,
)
from lib.book_sync import (
    LINE_FRAG_RE,
    MD_LINK_RE,
    format_line_fragment,
    infer_implicit_symbol,
    is_inside_outer_backticks,
    parse_anchor_title,
)
from lib.enums import BookGate
from lib.markdown import FENCE_OPEN_RE, iter_markdown_lines, split_yaml_frontmatter, update_fence_state
from lib.markdown import TRANSCLUDE_SLICE_RE as TRANSCLUDE_RE
from lib.paths import resolve_repo_target as resolve_target_file


def check_transclusion_bounds_and_width(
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
        append_unique(
            errors,
            f"[{rel_chap}:{idx}] Transclusion spans {exp_e - exp_s + 1} lines (limit {MAX_TRANSCLUSION_LINES}); "
            f"move mechanics to inline source comments or add '<!-- book-gate: {BookGate.ALLOW_LONG_SLICE} (<reason>) -->'",
        )
    if allow_wide_fence:
        return
    for offset, src_raw in enumerate(src_lines[exp_s - 1 : exp_e], start=exp_s):
        if len(src_raw) > MAX_CODE_FENCE_COLS:
            append_unique(
                errors,
                f"[{rel_chap}:{idx}] Transcluded line {target_path.name}:{offset} is {len(src_raw)} chars "
                f"(limit {MAX_CODE_FENCE_COLS}); wrap source comment/code or add '<!-- book-gate: {BookGate.ALLOW_WIDE_FENCE} (<reason>) -->'",
            )
            break


def validate_transclusion(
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
        append_unique(errors, f"[{rel_chap}:{idx}] Transclusion escapes repository root: '{raw_target}'")
        return True
    if not target_path.exists() or not target_path.is_file():
        append_unique(errors, f"[{rel_chap}:{idx}] Transcluded file does not exist: '{raw_target}'")
        return True

    src_lines = read_lines_cached(target_path, file_cache)
    if start_s is not None:
        s_ln = int(start_s)
        e_ln = int(end_s) if end_s is not None else s_ln
        if not (1 <= s_ln <= e_ln <= len(src_lines)):
            append_unique(
                errors,
                f"[{rel_chap}:{idx}] Out-of-bounds transclusion #L{s_ln}-L{e_ln} "
                f"for '{raw_target}' ({len(src_lines)} lines)",
            )
            return True

    if pending_anchor is None:
        append_unique(
            errors,
            f"[{rel_chap}:{idx}] Missing '<!-- book-sync: <anchor> -->' before transclusion '{raw_target}'",
        )
        return True

    _, spec = pending_anchor
    try:
        exp_s, exp_e = resolve_anchor(target_path, spec)
    except AnchorError as exc:
        append_unique(errors, f"[{rel_chap}:{idx}] {exc}")
        return True

    exp_frag = format_line_fragment(exp_s, exp_e)
    actual_frag = format_line_fragment(int(start_s), int(end_s or start_s)) if start_s else ""
    if actual_frag != exp_frag:
        append_unique(
            errors,
            f"[{rel_chap}:{idx}] Transclusion drift for '{spec}': got '{actual_frag}', expected '{exp_frag}'",
        )
    check_transclusion_bounds_and_width(
        src_lines, exp_s, exp_e, target_path, rel_chap, idx, allow_long_slice, allow_wide_fence, errors
    )
    return True


def validate_line_fragment_link(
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
    src_lines = read_lines_cached(target_path, file_cache)
    if not (1 <= s_ln <= e_ln <= len(src_lines)):
        append_unique(
            errors,
            f"[{rel_chap}:{idx}] Out-of-bounds line citation '{href}' ({len(src_lines)} lines)",
        )
        return
    spec = parse_anchor_title(title) or infer_implicit_symbol(label)
    if spec is None:
        append_unique(
            errors,
            f"[{rel_chap}:{idx}] Unanchored #L link '{href}' (add symbol label or '\"anchor: <spec>\"' title)",
        )
        return
    try:
        exp_s, exp_e = resolve_anchor(target_path, spec)
    except AnchorError as exc:
        append_unique(errors, f"[{rel_chap}:{idx}] {exc}")
        return
    if (s_ln, e_ln) != (exp_s, exp_e):
        append_unique(
            errors,
            f"[{rel_chap}:{idx}] Line link drift for '{spec}': got '#{frag}', expected '{format_line_fragment(exp_s, exp_e)}'",
        )


def validate_markdown_links(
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
            append_unique(errors, f"[{rel_chap}:{idx}] Path escapes repository root: '{href}'")
            continue
        if not target_path.exists():
            append_unique(errors, f"[{rel_chap}:{idx}] Broken relative link target '{href}'")
            continue
        count += 1
        if frag and target_path.is_file():
            validate_line_fragment_link(label, href, frag, title, target_path, rel_chap, idx, file_cache, errors)
    return count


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


def validate_mermaid_block(rel_chap: Path, block: FenceBlock, errors: list[str]) -> None:
    """Validate Mermaid topology (`flowchart TD` vs wide `LR`) and `sequenceDiagram` semicolons."""
    non_empty = [(ln_no, txt.strip()) for ln_no, txt in block.lines if txt.strip()]
    parsed = _mermaid_header_and_body(non_empty)
    if parsed is None:
        return
    arrows = sum(len(MERMAID_ARROW_RE.findall(txt)) for _, txt in parsed.body_lines if not txt.startswith("%%"))
    if MERMAID_LR_RE.match(parsed.header_text) and arrows >= MAX_MERMAID_LR_EDGES and not block.allow_wide_mermaid:
        append_unique(
            errors,
            f"[{rel_chap}:{parsed.header_line}] Wide horizontal Mermaid diagram ({arrows} edges) shrinks in VitePress; "
            f"use 'flowchart TD' or add '<!-- book-gate: {BookGate.ALLOW_WIDE_MERMAID} (<reason>) -->'",
        )
    if parsed.header_text.startswith("sequenceDiagram"):
        for ln_no, txt in parsed.body_lines:
            if txt.startswith("%%"):
                continue
            if SEQ_MSG_SEMI_RE.match(HTML_ENTITY_RE.sub("", txt)):
                append_unique(
                    errors,
                    f"[{rel_chap}:{ln_no}] Semicolon ';' inside Mermaid sequenceDiagram message triggers parse failure",
                )


def validate_fenced_block(rel_chap: Path, block: FenceBlock, errors: list[str]) -> None:
    """Enforce zero raw ASCII-art fences, column width caps, and readable Mermaid topology."""
    norm_lang = block.lang.strip().split()[0].lower() if block.lang.strip() else ""
    if norm_lang == "mermaid":
        validate_mermaid_block(rel_chap, block, errors)

    is_ascii = norm_lang in ASCII_FENCE_LANGS
    if is_ascii and not block.allow_ascii_fence:
        append_unique(
            errors,
            f"[{rel_chap}:{block.open_line}] Raw ASCII/text diagram fence ('{norm_lang or 'unlabelled'}') banned; "
            f"use a Vue widget or Mermaid figure (or add '<!-- book-gate: {BookGate.ALLOW_ASCII_FENCE} (<reason>) -->')",
        )
    for ln_no, raw in block.lines:
        if m := DATASHEET_SHORTHAND_RE.search(raw):
            append_unique(
                errors,
                f"[{rel_chap}:{ln_no}] Cryptic bit-slice shorthand '{m.group(0)}'; use explicit 'Bits A..B' labels",
            )
    if block.allow_wide_fence:
        return
    max_cols = MAX_ASCII_FENCE_COLS if is_ascii else MAX_CODE_FENCE_COLS
    for ln_no, raw in block.lines:
        if len(raw) > max_cols:
            append_unique(
                errors,
                f"[{rel_chap}:{ln_no}] Fenced line is {len(raw)} chars (limit {max_cols} for '{norm_lang or 'ascii'}'); "
                f"wrap text or add '<!-- book-gate: {BookGate.ALLOW_WIDE_FENCE} (<reason>) -->'",
            )
            break


def flush_unused_anchor(
    rel_chap: Path, pending_anchor: tuple[int, str] | None, errors: list[str]
) -> None:
    """Report any unconsumed `book-sync` directive that did not immediately precede `<<<`."""
    if pending_anchor is not None:
        append_unique(
            errors,
            f"[{rel_chap}:{pending_anchor[0]}] Unused book-sync directive '{pending_anchor[1]}' "
            "(must immediately precede a '<<<' transclusion)",
        )


def flush_unused_gates(
    rel_chap: Path, pending_gates: dict[str, tuple[int, str]], keep_slice: bool, errors: list[str]
) -> None:
    """Report and clear unused `book-gate` directives before unrelated chapter content."""
    for kind in list(pending_gates):
        if keep_slice and kind in (BookGate.ALLOW_LONG_SLICE, BookGate.ALLOW_WIDE_FENCE):
            continue
        gate_ln, _ = pending_gates.pop(kind)
        append_unique(
            errors,
            f"[{rel_chap}:{gate_ln}] Unused book-gate directive '{kind}' (must immediately precede target block)",
        )


def handle_fence_transition(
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
        allow_wf = pending_gates.pop(BookGate.ALLOW_WIDE_FENCE, None) is not None
        allow_wm = pending_gates.pop(BookGate.ALLOW_WIDE_MERMAID, None) is not None
        allow_af = pending_gates.pop(BookGate.ALLOW_ASCII_FENCE, None) is not None
        flush_unused_gates(rel_chap, pending_gates, keep_slice=False, errors=errors)
        return FenceBlock(line_num, lang, allow_wf, allow_wm, allow_af)
    if fence_meta is not None:
        validate_fenced_block(rel_chap, fence_meta, errors)
    return None


def validate_chapter_details(lines: list[str], rel_chap: Path, errors: list[str]) -> None:
    """Ban collapsible `<details>` quiz toggles in textbook chapters."""
    active_fence: tuple[str, int] | None = None

    for idx, raw_line in enumerate(lines, start=1):
        stripped = raw_line.strip()
        active_fence, toggled = update_fence_state(stripped, active_fence)
        if toggled or active_fence is not None:
            continue
        if "<details" in stripped.lower():
            append_unique(
                errors,
                f"[{rel_chap}:{idx}] Collapsible '<details>' quiz toggle is banned; "
                "show worked steps visibly woven into section prose instead",
            )


def validate_no_double_hr(lines: list[str], rel_doc: Path, errors: list[str]) -> None:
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
            append_unique(
                errors,
                f"[{rel_doc}:{pending_rule_idx}] Redundant horizontal rule '---' immediately before '##' heading; "
                "VitePress headings already draw a top border",
            )
        pending_rule_idx = None
