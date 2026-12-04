"""SystemVerilog, C, header, and assembly quality and linter gates.

Purpose:
  Enforce top contract headers, port/clock-domain contracts, explained
  `verilator lint_off` comments, `<= 80`-LOC SV `always*` blocks and C functions,
  C header include guards, `verilator --lint-only -Wall`, and `gcc`/`clang` syntax checks.

Usage:
  from lib.code_lint.rtl_and_c import check_rtl_or_c_file, rtl_search_dirs

Invariants:
  - Pure stdlib-only with zero PyYAML or third-party dependencies.
"""

from __future__ import annotations

import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path

from lib.anchors import AnchorError, find_matching_brace_end, match_c_function_header
from lib.code_lint.config import (
    C_EXEMPT_SCAN_LINES,
    C_EXTS,
    C_GUARD_SCAN_LINES,
    C_HEADER_GUARD_RE,
    CONTRACT_HEADER_SCAN_LINES,
    IGNORED_PARTS,
    MAX_FUNC_LINES,
    MAX_HDL_BLOCK_LINES,
    PRAGMA_ONCE_RE,
    SV_ALWAYS_RE,
    SV_ELSE_RE,
    SV_EXTS,
    SV_PORT_DECL_RE,
    SV_SCAN_TOKEN_RE,
    SV_SOURCE_EXTS,
    SV_STRIP_LINE_RE,
    TOOLS_VERILATOR,
    VERILATOR_LINT_OFF_RE,
    has_code_gate_exemption,
    has_preceding_comment,
    line_has_code_gate,
    run_command_error,
)
from lib.enums import CodeGate
from lib.paths import relativize_path


def rtl_search_dirs(path: Path, root_dir: Path) -> list[Path]:
    """Return unique RTL search directories (`-y`/`-I`) inside `root_dir`, skipping ignored build folders."""
    resolved_root = root_dir.resolve()
    resolved_path = path.resolve()
    if resolved_path == resolved_root or not resolved_path.is_relative_to(resolved_root):
        return [resolved_path if resolved_path == resolved_root else resolved_path.parent]
    rtl_root = resolved_path.parent
    for parent in resolved_path.parents:
        if parent.name == "rtl":
            rtl_root = parent
            break
        if (candidate := parent / "rtl").is_dir():
            rtl_root = candidate
            break
        if parent == resolved_root:
            break
    dirs = [resolved_path.parent]
    if rtl_root not in dirs:
        dirs.append(rtl_root)
    for candidate in sorted(rtl_root.rglob("*")):
        rel_parts = candidate.relative_to(rtl_root).parts
        if candidate.is_dir() and not (IGNORED_PARTS & set(rel_parts)) and candidate not in dirs:
            dirs.append(candidate)
    return dirs


def _strip_sv_comments_and_strings(line: str, in_block_comment: bool) -> tuple[str, bool]:
    """Strip single-line/multi-line SystemVerilog comments and strings from `line`."""
    cur = line
    if in_block_comment:
        if "*/" not in cur:
            return "", True
        _, _, cur = cur.partition("*/")
        in_block_comment = False
    # Replace inline comments/strings with a space so adjacent SV tokens (`end/*c*/else`) never glue together.
    cur = SV_STRIP_LINE_RE.sub(" ", cur)
    if "/*" in cur:
        cur, _, _ = cur.partition("/*")
        in_block_comment = True
    return cur, in_block_comment


def _next_sv_code_starts_with_else(lines: list[str], next_idx: int, in_block_comment: bool) -> bool:
    """Return True if the next non-empty stripped SystemVerilog line starts with `else`."""
    comment_state = in_block_comment
    for k in range(next_idx, len(lines)):
        code, comment_state = _strip_sv_comments_and_strings(lines[k], comment_state)
        if code.strip():
            return bool(SV_ELSE_RE.match(code))
    return False


def _scan_sv_always_end(
    lines: list[str], start_idx: int, top_code: str, in_block_comment: bool
) -> tuple[int, bool]:
    """Return 0-based `(end_idx, ending_block_comment)` for an `always*` block starting at `start_idx`."""
    depth = 0
    paren_depth = 0
    open_ifs = 0
    expect_stmt = True
    end_idx = start_idx
    inner_comment = in_block_comment
    for j in range(start_idx, len(lines)):
        code_part, inner_comment = (
            (top_code, in_block_comment) if j == start_idx else _strip_sv_comments_and_strings(lines[j], inner_comment)
        )
        end_idx = j
        hit_outer_else = False
        for tok in SV_SCAN_TOKEN_RE.findall(code_part):
            if tok == "(":
                paren_depth += 1
            elif tok == ")":
                paren_depth = max(0, paren_depth - 1)
            elif paren_depth > 0:
                continue
            elif tok in {"begin", "case", "casex", "casez"}:
                depth += 1
                expect_stmt = False
            elif tok in {"end", "endcase"}:
                depth = max(0, depth - 1)
            elif depth > 0:
                continue
            elif tok in {"if", "assert", "assume"}:
                open_ifs += 1
                expect_stmt = True
            elif tok == "else":
                if open_ifs == 0 and not expect_stmt:
                    hit_outer_else = True
                    break
                open_ifs = max(0, open_ifs - 1)
                expect_stmt = True
            elif tok == ";":
                expect_stmt = False
        if hit_outer_else:
            break
        if depth == 0 and paren_depth == 0 and not expect_stmt:
            if open_ifs > 0 and _next_sv_code_starts_with_else(lines, j + 1, inner_comment):
                continue
            break
    return end_idx, inner_comment


def _check_sv_always_blocks(lines: list[str], rel: Path, errors: list[str]) -> None:
    """Enforce `<= MAX_HDL_BLOCK_LINES` cap on SystemVerilog `always*` blocks."""
    idx = 0
    in_block_comment = False
    while idx < len(lines):
        top_code, in_block_comment = _strip_sv_comments_and_strings(lines[idx], in_block_comment)
        if m := SV_ALWAYS_RE.match(top_code):
            start_lineno = idx + 1
            end_idx, in_block_comment = _scan_sv_always_end(lines, idx, top_code, in_block_comment)
            length = end_idx - idx + 1
            if length > MAX_HDL_BLOCK_LINES and not (
                has_code_gate_exemption(lines, start_lineno, CodeGate.ALLOW_LONG_BLOCK, comment_prefixes=("//", "/*"))
                or has_code_gate_exemption(lines, start_lineno, CodeGate.ALLOW_LONG_DISPATCH, comment_prefixes=("//", "/*"))
            ):
                errors.append(
                    f"[{rel}:{start_lineno}] SystemVerilog '{m.group(1)}' block is {length} lines "
                    f"(limit {MAX_HDL_BLOCK_LINES}; split or add '// code-gate: {CodeGate.ALLOW_LONG_BLOCK} (<reason>)')"
                )
            idx = end_idx + 1
            continue
        idx += 1


def _check_c_functions_and_headers(
    path: Path,
    lines: list[str],
    rel: Path,
    root_dir: Path,
    errors: list[str],
    *,
    which_fn: Callable[[str], str | None] | None,
    run_fn: Callable[..., subprocess.CompletedProcess[str]] | None,
) -> None:
    """Check `.h` include guards, `<= 80`-line C functions (`.c`/`.h`), and `gcc`/`clang` syntax on `.c`."""
    resolved_path = path.resolve()
    is_header = resolved_path.suffix.lower() == ".h"
    if is_header:
        head = "\n".join(lines[:C_GUARD_SCAN_LINES])
        has_guard = bool(PRAGMA_ONCE_RE.search(head) or C_HEADER_GUARD_RE.search(head))
        if not has_guard:
            errors.append(f"[{rel}:1] C header missing include guard ('#pragma once' or '#ifndef ... #define ...')")

    idx = 0
    while idx < len(lines):
        hit = match_c_function_header(lines, idx)
        if hit is None:
            idx += 1
            continue
        fn_name, brace_idx = hit
        try:
            end = find_matching_brace_end(lines, brace_idx, str(rel))
        except AnchorError as exc:
            errors.append(f"[{rel}:{idx + 1}] {exc}")
            break
        if end - idx > MAX_FUNC_LINES and not has_code_gate_exemption(
            lines, idx + 1, CodeGate.ALLOW_LONG_DISPATCH, comment_prefixes=("//", "/*")
        ):
            errors.append(
                f"[{rel}:{idx + 1}] C function '{fn_name}' is {end - idx} lines "
                f"(limit {MAX_FUNC_LINES}; split or add '// code-gate: {CodeGate.ALLOW_LONG_DISPATCH} (<reason>)')"
            )
        idx = end

    if is_header or any(line_has_code_gate(ln, CodeGate.ALLOW_TARGET_COMPILER) for ln in lines[:C_EXEMPT_SCAN_LINES]):
        return
    which = which_fn or shutil.which
    c_bin = which("gcc") or which("clang")
    if not c_bin:
        errors.append(f"[{rel}] Missing required C compiler ('gcc' or 'clang') on PATH")
    elif err := run_command_error(
        [c_bin, "-fsyntax-only", "-Wall", "-Wextra", "-Werror", f"-I{resolved_path.parent}", str(resolved_path)],
        root_dir,
        f"[{rel}] {Path(c_bin).name} -fsyntax-only",
        run_fn=run_fn,
    ):
        errors.append(err)


def check_rtl_or_c_file(
    path: Path,
    root_dir: Path,
    *,
    which_fn: Callable[[str], str | None] | None = None,
    run_fn: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> list[str]:
    """Validate contracts, guards, block lengths, and linters on `.sv`/`.v`/`.svh`/`.c`/`.h`/`.S`."""
    resolved_root = root_dir.resolve()
    resolved_path = path.resolve()
    rel = relativize_path(resolved_path, resolved_root)
    lines = resolved_path.read_text(encoding="utf-8").splitlines()
    errors: list[str] = []
    head = "\n".join(lines[:CONTRACT_HEADER_SCAN_LINES])
    if "Purpose:" not in head:
        errors.append(f"[{rel}:1] Missing top contract header containing 'Purpose:'")

    suf = resolved_path.suffix.lower()
    if suf in C_EXTS:
        _check_c_functions_and_headers(
            resolved_path, lines, rel, resolved_root, errors, which_fn=which_fn, run_fn=run_fn
        )
        return errors
    if suf not in SV_EXTS:
        return errors

    for lineno, line in enumerate(lines, start=1):
        if VERILATOR_LINT_OFF_RE.search(line) and not has_preceding_comment(
            lines, lineno, comment_prefixes=("//", "/*")
        ):
            errors.append(f"[{rel}:{lineno}] Unexplained 'verilator lint_off'; add comment explaining why")

    if suf in SV_SOURCE_EXTS and "Ports:" not in head and "Clock Domain" not in head:
        stripped_sv: list[str] = []
        in_comment = False
        for line in lines:
            code_line, in_comment = _strip_sv_comments_and_strings(line, in_comment)
            stripped_sv.append(code_line)
        if SV_PORT_DECL_RE.search("\n".join(stripped_sv)):
            errors.append(f"[{rel}:1] SystemVerilog module with ports missing 'Ports:' or 'Clock Domain' contract")
    _check_sv_always_blocks(lines, rel, errors)
    if suf == ".svh":
        return errors

    verilator_bin = (which_fn or shutil.which)("verilator") or (
        str(p) if (p := resolved_root / TOOLS_VERILATOR).is_file() else None
    )
    if not verilator_bin:
        errors.append(f"[{rel}] Missing required RTL linter 'verilator' on PATH or {TOOLS_VERILATOR.parent}")
    else:
        inc_flags: list[str] = []
        for sdir in rtl_search_dirs(resolved_path, resolved_root):
            inc_flags.extend(["-y", str(sdir), f"-I{sdir}"])
        if err := run_command_error(
            [verilator_bin, "--lint-only", "-Wall", *inc_flags, str(resolved_path)],
            resolved_root,
            f"[{rel}] verilator --lint-only",
            run_fn=run_fn,
        ):
            errors.append(err)
    return errors
