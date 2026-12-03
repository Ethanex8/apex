#!/usr/bin/env python3
"""Static AST, Ruff, mypy, ShellCheck, C/H, and multi-module RTL quality gate.

Purpose:
  Enforce the Pass-2 and Pass-4 standards from `code-author` across all
  Python, Shell, SystemVerilog, C/Header, and Assembly files under `scripts/`
  and `systems/`:
    - Python: module + 100% class/function/test docstrings, `<= 80`-line functions,
      `> 2`-item tuple bans, top-level imports, single-invariant non-tautological
      test asserts, explained pragmas, `ruff check`, and `mypy`.
    - Shell: `bash -n`, `shellcheck -x`, `set -euo pipefail`, `Purpose:`/`Usage:`
      header, function doc comments, explained `# shellcheck` directives, and
      CWD-safe sourcing/paths.
    - SystemVerilog / C / Header / Assembly: contract headers (`Purpose:`, plus
      `Ports:`/`Clock Domain` on RTL modules with ports), `.h` include guards,
      `<= 80`-line C functions and SV `always` blocks, `gcc -fsyntax-only`, and
      multi-module `verilator --lint-only -Wall` with `-y`/`-I` RTL search paths.

Usage:
  python3 scripts/check_code.py
  python3 scripts/check_code.py path/to/file1.py path/to/dir/

Outputs:
  Prints validated file counts and exits 0 cleanly, or prints every violation and exits 1.
"""

from __future__ import annotations

import argparse
import ast
import io
import re
import shutil
import subprocess
import sys
import tokenize
from dataclasses import dataclass
from pathlib import Path

from _common import ROOT_DIR, print_error_list, relativize_path, resolve_root
from code_anchors import AnchorError, find_matching_brace_end, match_c_function_header

IGNORED_PARTS = {".git", ".tools", ".venv", "__pycache__", "node_modules", "dist", "sim_build"}
C_EXTS = {".c", ".h"}
SV_SOURCE_EXTS = {".sv", ".v"}
SV_EXTS = SV_SOURCE_EXTS | {".svh"}
ASM_EXTS = {".s"}
RTL_OR_C_EXTS = SV_EXTS | C_EXTS | ASM_EXTS
SUPPORTED_EXTS = {".py", ".sh"} | RTL_OR_C_EXTS
MAX_FUNC_LINES = 80
MAX_HDL_BLOCK_LINES = 80
MAX_RETURN_TUPLE_ITEMS = 2
SH_HEADER_SCAN_LINES = 40
C_GUARD_SCAN_LINES = 50
C_EXEMPT_SCAN_LINES = 45
CONTRACT_HEADER_SCAN_LINES = 45
# Keep mypy stub packages explicit so local VMs with isolated pipx mypy match CI's Cocotb/PyYAML/pytest checks.
MYPY_UV_PACKAGES: tuple[str, ...] = ("mypy", "types-PyYAML", "pytest", "cocotb")
TOOLS_VENV_PYTHON = Path(".tools") / ".venv" / "bin" / "python"
TOOLS_VERILATOR = Path(".tools") / "oss-cad-suite" / "bin" / "verilator"

CODE_GATE_RE = re.compile(
    r"(?:#|//)\s*code-gate:\s*"
    r"(allow-long-dispatch|allow-long-block|allow-tuple-return|allow-local-import|"
    r"allow-compound-assert|allow-target-compiler|allow-tautology)"
    r"\s*\(([^)]+)\)"
)
PRAGMA_RE = re.compile(r"#\s*(?:ruff:\s*noqa|noqa|type:\s*ignore)\b")
NOQA_EXPLAINED_RE = re.compile(r"#\s*(?:ruff:\s*noqa|noqa|type:\s*ignore)\b[^\n]*?(?:—|--|-)\s+\S+")
SH_STRICT_MODE_RE = re.compile(r"^\s*set\s+-euo\s+pipefail\b", re.MULTILINE)
SH_FUNC_RE = re.compile(r"^\s*(?:function\s+([A-Za-z_]\w*)(?:\s*\(\s*\))?|([A-Za-z_]\w*)\s*\(\s*\))\s*(?:\{|$)")
SHELLCHECK_RE = re.compile(r"#\s*shellcheck\s+([^\n]+)")
VERILATOR_LINT_RE = re.compile(r"(?://|/\*)\s*verilator\s+lint_(?:off|on)\b")
VERILATOR_LINT_OFF_RE = re.compile(r"(?://|/\*)\s*verilator\s+lint_off\b")
# Flag CWD-relative `source`/`.` targets at command start: allow `/abs` in any quotes,
# `$VAR` unquoted or double-quoted, optional `--`, and `~/...` or `<(...)` only unquoted.
CWD_SOURCE_RE = re.compile(
    r"""(?:^|[;&|{(!]|(?:^|;;|\bin)\s*\(?[^\s();&|]+(?:\s*\|\s*[^\s();&|]+)*\))\s*"""
    r"""(?:(?:then|do|else|if|elif)\s+)?(?:source|\.)\s+(?:--\s+)?"""
    r"""(?:'(?!/)[^']|"(?![/$])[^"]|(?!(?:--\s|[/$~<'"]))\S)"""
)
SV_PORT_DECL_RE = re.compile(r"\b(?:input|output|inout)\b")
SV_ALWAYS_RE = re.compile(r"^\s*(always(?:_ff|_comb|_latch)?)\b")
SV_STRIP_LINE_RE = re.compile(r'/\*.*?\*/|//.*$|"(?:\\.|[^"\\])*"')
SV_SCAN_TOKEN_RE = re.compile(r"\b(?:begin|end|case|casex|casez|endcase|if|else|assert|assume)\b|[();]")
SV_ELSE_RE = re.compile(r"^\s*else\b")
PRAGMA_ONCE_RE = re.compile(r"^\s*#\s*pragma\s+once\b", re.MULTILINE)
C_HEADER_GUARD_RE = re.compile(r"^\s*#\s*ifndef\s+(\w+)\b.*?^\s*#\s*define\s+\1\b", re.DOTALL | re.MULTILINE)


def _scan_dir_targets(base: Path, root_dir: Path, seen: set[Path]) -> None:
    """Recursively collect supported source files under `base`, skipping ignored folders."""
    resolved_root = root_dir.resolve()
    for path in base.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in SUPPORTED_EXTS:
            continue
        rel_parts = path.relative_to(resolved_root).parts if path.is_relative_to(resolved_root) else path.parts
        if any(part in IGNORED_PARTS for part in rel_parts):
            continue
        seen.add(path.resolve())


def collect_target_files(
    root_dir: Path, explicit: list[str] | None = None
) -> tuple[list[Path], list[str]]:
    """Return `(valid_paths, errors)` under `scripts/` and `systems/` or explicit files/dirs."""
    seen: set[Path] = set()
    if explicit:
        errors: list[str] = []
        for raw in explicit:
            p = Path(raw).resolve()
            if p.is_dir():
                _scan_dir_targets(p, root_dir, seen)
            elif not p.is_file():
                errors.append(f"Target file does not exist: '{raw}'")
            elif p.suffix.lower() not in SUPPORTED_EXTS:
                errors.append(f"Unsupported file extension '{p.suffix}' for '{raw}'")
            else:
                seen.add(p)
        return sorted(seen), errors

    for folder in ("scripts", "systems"):
        base = root_dir / folder
        if base.exists():
            _scan_dir_targets(base, root_dir, seen)
    return sorted(seen), []


def _line_has_code_gate(line: str, gate_name: str) -> bool:
    """Return True if `line` carries a reasoned `code-gate: <gate_name> (<reason>)` directive."""
    return any(m.group(1) == gate_name and bool(m.group(2).strip()) for m in CODE_GATE_RE.finditer(line))


def _preceding_comment_text(
    lines: list[str],
    idx: int,
    py_comments: dict[int, list[str]] | None,
    comment_prefixes: tuple[str, ...] = ("#",),
) -> str | None:
    """Return stripped comment text at 0-based `idx` if it is a pure comment line, else `None`."""
    stripped = lines[idx].lstrip()
    if py_comments is not None:
        return stripped if stripped.startswith("#") and stripped in py_comments.get(idx + 1, ()) else None
    return stripped if stripped.startswith(comment_prefixes) else None


def _has_code_gate_exemption(
    lines: list[str],
    start_lineno: int,
    gate_name: str,
    allow_inline: bool = False,
    end_lineno: int | None = None,
    py_comments: dict[int, list[str]] | None = None,
    comment_prefixes: tuple[str, ...] = ("#",),
) -> bool:
    """Return True if a reasoned `code-gate` directive immediately precedes (or, with `allow_inline`, is on) the target span."""
    if allow_inline:
        span_end = end_lineno or start_lineno
        for ln in range(start_lineno, span_end + 1):
            # When auditing Python, inspect tokenized comments only so string literals cannot bypass gates.
            if py_comments is not None:
                candidates: tuple[str, ...] | list[str] = py_comments.get(ln, ())
            elif 1 <= ln <= len(lines):
                candidates = (lines[ln - 1],)
            else:
                candidates = ()
            if any(_line_has_code_gate(text, gate_name) for text in candidates):
                return True
    # Convert 1-indexed `start_lineno` to the 0-indexed line immediately preceding it without crossing blank lines.
    idx = min(start_lineno - 2, len(lines) - 1)
    while idx >= 0 and (comment := _preceding_comment_text(lines, idx, py_comments, comment_prefixes)) is not None:
        if _line_has_code_gate(comment, gate_name):
            return True
        idx -= 1
    return False


def _has_preceding_comment(
    lines: list[str],
    lineno: int,
    py_comments: dict[int, list[str]] | None = None,
    comment_prefixes: tuple[str, ...] = ("#",),
) -> bool:
    """Return True if a contiguous non-empty, non-shebang, non-pragma comment precedes 1-based `lineno`."""
    # Walk strictly upward across contiguous comment lines (stopping on blank/code lines) so stacked
    # `# shellcheck` / `verilator lint_off` / pragma directives share one explanation above without crossing blank gaps.
    idx = min(lineno - 2, len(lines) - 1)
    while idx >= 0:
        stripped = _preceding_comment_text(lines, idx, py_comments, comment_prefixes)
        if stripped is None:
            return False
        comment_body = stripped.removeprefix("/*").removesuffix("*/").lstrip("#/*").strip()
        if (
            not comment_body
            or stripped.startswith("#!")
            or PRAGMA_RE.match(stripped)
            or SHELLCHECK_RE.match(stripped)
            or VERILATOR_LINT_RE.match(stripped)
        ):
            idx -= 1
            continue
        return True
    return False


def _python_comment_map(text: str) -> dict[int, list[str]]:
    """Map 1-based line numbers to tokenized Python `COMMENT` strings."""
    comments: dict[int, list[str]] = {}
    for tok in tokenize.generate_tokens(io.StringIO(text).readline):
        if tok.type == tokenize.COMMENT:
            comments.setdefault(tok.start[0], []).append(tok.string)
    return comments


def _check_python_pragmas(
    comments: dict[int, list[str]], lines: list[str], rel: Path, errors: list[str]
) -> None:
    """Scan tokenized Python `COMMENT` entries so unexplained `# noqa` / `# type: ignore` fail fast."""
    for ln_num, line_comments in comments.items():
        for comment in line_comments:
            if (
                PRAGMA_RE.search(comment)
                and not NOQA_EXPLAINED_RE.search(comment)
                and not _has_preceding_comment(lines, ln_num, py_comments=comments)
            ):
                errors.append(
                    f"[{rel}:{ln_num}] Unexplained '# noqa'/'# type: ignore' pragma; add '— <reason>'"
                )


def _subscript_head_name(node: ast.expr) -> str | None:
    """Return the bare type name for `Name` or `Attribute` subscript bases (`tuple`, `Callable`, `Literal`)."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def _is_untyped_or_generic_return(ret_node: ast.expr | None) -> bool:
    """Return True when `ret_node` is absent or permits an untyped/generic return (`Any`, `object`, bare `tuple`)."""
    if ret_node is None:
        return True
    if isinstance(ret_node, ast.Constant) and isinstance(ret_node.value, str):
        try:
            return _is_untyped_or_generic_return(ast.parse(ret_node.value, mode="eval").body)
        except SyntaxError:
            return False
    if isinstance(ret_node, ast.BinOp) and isinstance(ret_node.op, ast.BitOr):
        return _is_untyped_or_generic_return(ret_node.left) or _is_untyped_or_generic_return(ret_node.right)
    if isinstance(ret_node, ast.Subscript) and _subscript_head_name(ret_node.value) in {"Optional", "Union"}:
        elts = ret_node.slice.elts if isinstance(ret_node.slice, ast.Tuple) else [ret_node.slice]
        return any(_is_untyped_or_generic_return(elt) for elt in elts)
    return _subscript_head_name(ret_node) in {"Any", "object", "tuple", "Tuple"}


def _large_return_tuple_arity(ret_node: ast.expr | None) -> int | None:
    """Return element count if `ret_node` yields a `> MAX_RETURN_TUPLE_ITEMS` tuple (skipping `Literal`/`Callable` params)."""
    if ret_node is None:
        return None
    if isinstance(ret_node, ast.Constant) and isinstance(ret_node.value, str):
        try:
            return _large_return_tuple_arity(ast.parse(ret_node.value, mode="eval").body)
        except SyntaxError:
            return None
    if isinstance(ret_node, ast.Subscript):
        head = _subscript_head_name(ret_node.value)
        if head == "Literal":
            return None
        if head == "Callable" and isinstance(ret_node.slice, ast.Tuple) and len(ret_node.slice.elts) == 2:
            # Inspect only `Callable[[params...], return_type]`'s return position, not callback argument types.
            return _large_return_tuple_arity(ret_node.slice.elts[1])
        if (
            head in {"tuple", "Tuple"}
            and isinstance(ret_node.slice, ast.Tuple)
            and len(ret_node.slice.elts) > MAX_RETURN_TUPLE_ITEMS
        ):
            return len(ret_node.slice.elts)
        return _large_return_tuple_arity(ret_node.slice)
    for child in ast.iter_child_nodes(ret_node):
        if isinstance(child, ast.expr) and (arity := _large_return_tuple_arity(child)) is not None:
            return arity
    return None


def _large_return_stmt_arity(fn_node: ast.FunctionDef | ast.AsyncFunctionDef) -> int | None:
    """Return tuple arity if any direct `return a, b, c` in `fn_node` exceeds `MAX_RETURN_TUPLE_ITEMS`."""
    stack: list[ast.AST] = list(fn_node.body)
    while stack:
        cur = stack.pop()
        if isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if (
            isinstance(cur, ast.Return)
            and isinstance(cur.value, ast.Tuple)
            and len(cur.value.elts) > MAX_RETURN_TUPLE_ITEMS
        ):
            return len(cur.value.elts)
        stack.extend(ast.iter_child_nodes(cur))
    return None


def _is_tautological_assert(test_node: ast.expr) -> bool:
    """Return True when a test assertion checks only constant literals (`assert True`, `assert 1 == 1`)."""
    if isinstance(test_node, ast.Constant):
        return True
    if isinstance(test_node, ast.Compare) and isinstance(test_node.left, ast.Constant):
        return all(isinstance(comp, ast.Constant) for comp in test_node.comparators)
    return False


def _check_python_function(
    node: ast.FunctionDef | ast.AsyncFunctionDef,
    lines: list[str],
    py_comments: dict[int, list[str]],
    rel: Path,
    errors: list[str],
) -> None:
    """Enforce docstring, length cap, and return-tuple clarity on a Python function or method."""
    if not ast.get_docstring(node):
        errors.append(f"[{rel}:{node.lineno}] Missing docstring on function '{node.name}'")
    first_ln = min([d.lineno for d in node.decorator_list] + [node.lineno])
    end_ln = node.end_lineno or node.lineno
    length = end_ln - node.lineno + 1
    if length > MAX_FUNC_LINES and not _has_code_gate_exemption(
        lines, first_ln, "allow-long-dispatch", py_comments=py_comments
    ):
        errors.append(
            f"[{rel}:{node.lineno}] Function '{node.name}' is {length} lines "
            f"(limit {MAX_FUNC_LINES}; split or add '# code-gate: allow-long-dispatch (<reason>)')"
        )
    arity = _large_return_tuple_arity(node.returns)
    # Only fall back to return-statement inspection when unannotated/generic so `-> tuple[str, ...]` stays allowed.
    if arity is None and _is_untyped_or_generic_return(node.returns):
        arity = _large_return_stmt_arity(node)
    if arity is not None and not _has_code_gate_exemption(
        lines, first_ln, "allow-tuple-return", py_comments=py_comments
    ):
        errors.append(
            f"[{rel}:{node.lineno}] Function '{node.name}' returns a {arity}-item positional tuple "
            f"(limit {MAX_RETURN_TUPLE_ITEMS}); return a @dataclass or NamedTuple"
        )


def _check_function_local_imports(
    fn_node: ast.FunctionDef | ast.AsyncFunctionDef,
    lines: list[str],
    py_comments: dict[int, list[str]],
    rel: Path,
    seen_imports: set[tuple[int, int]],
    errors: list[str],
) -> None:
    """Flag nested `import` statements inside `fn_node` unless exempted via `allow-local-import`."""
    for sub in ast.walk(fn_node):
        if not isinstance(sub, (ast.Import, ast.ImportFrom)):
            continue
        key = (sub.lineno, sub.col_offset)
        # `ast.walk(tree)` visits nested functions both inside enclosing functions and standalone.
        if key in seen_imports or _has_code_gate_exemption(
            lines, sub.lineno, "allow-local-import", allow_inline=True, end_lineno=sub.end_lineno, py_comments=py_comments
        ):
            continue
        seen_imports.add(key)
        errors.append(
            f"[{rel}:{sub.lineno}] Local import inside function; move to module top "
            "or add '# code-gate: allow-local-import (<reason>)'"
        )


def _check_test_assert(
    node: ast.Assert, lines: list[str], py_comments: dict[int, list[str]], rel: Path, errors: list[str]
) -> None:
    """Enforce single-invariant and non-tautological assertions inside `test_*.py` files."""
    if (
        isinstance(node.test, ast.BoolOp)
        and isinstance(node.test.op, ast.And)
        and not _has_code_gate_exemption(
            lines,
            node.lineno,
            "allow-compound-assert",
            allow_inline=True,
            end_lineno=node.end_lineno,
            py_comments=py_comments,
        )
    ):
        errors.append(
            f"[{rel}:{node.lineno}] Compound 'assert ... and ...' in test file; "
            "split into one invariant per assert"
        )
    elif _is_tautological_assert(node.test) and not _has_code_gate_exemption(
        lines, node.lineno, "allow-tautology", allow_inline=True, end_lineno=node.end_lineno, py_comments=py_comments
    ):
        errors.append(
            f"[{rel}:{node.lineno}] Tautological constant assert in test file; assert a real computed invariant"
        )


def check_python_file(path: Path, root_dir: Path) -> list[str]:
    """Validate AST docstrings, function lengths, tuple returns, imports, and test asserts."""
    rel = relativize_path(path, root_dir)
    text = path.read_text(encoding="utf-8")
    # Match `ast.parse`/`tokenize.generate_tokens` newline boundaries (`\n`/`\r\n`/`\r`), unlike `str.splitlines()` on `\f`.
    lines = [ln.rstrip("\r\n") for ln in io.StringIO(text)]
    errors: list[str] = []

    try:
        tree = ast.parse(text)
    except SyntaxError as exc:
        return [f"[{rel}:{exc.lineno}] Python syntax error: {exc.msg}"]

    if not ast.get_docstring(tree):
        errors.append(f"[{rel}:1] Missing module docstring")

    py_comments = _python_comment_map(text)
    seen_imports: set[tuple[int, int]] = set()
    is_test_file = path.name.startswith("test_")
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and not ast.get_docstring(node):
            errors.append(f"[{rel}:{node.lineno}] Missing docstring on class '{node.name}'")
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            _check_python_function(node, lines, py_comments, rel, errors)
            _check_function_local_imports(node, lines, py_comments, rel, seen_imports, errors)
        elif is_test_file and isinstance(node, ast.Assert):
            _check_test_assert(node, lines, py_comments, rel, errors)

    _check_python_pragmas(py_comments, lines, rel, errors)
    return errors


@dataclass
class _ShQuoteFrame:
    """Per-scope quote and parenthesis nesting state for `_split_sh_code_and_comment`."""

    in_single: bool = False
    in_double: bool = False
    first_in_quote: bool = False
    paren_depth: int = 0


def _split_sh_code_and_comment(line: str) -> tuple[str, str]:
    """Return `(masked_code, comment_suffix)` masking quoted text across `$(...)` while preserving top-level quote prefixes."""
    out: list[str] = []
    # Track one `_ShQuoteFrame` per `$(...)` scope so nested quotes, subshells, and `$((...))` never invert outer state.
    stack: list[_ShQuoteFrame] = [_ShQuoteFrame()]
    escaped = False
    idx = 0
    while idx < len(line):
        ch = line[idx]
        frame = stack[-1]
        at_top = len(stack) == 1
        if escaped:
            escaped = False
            # Double-quoted escape pairs mask to `xx` so `\"` and `\$` never leak unmasked quotes or prefixes.
            out.append("x" if frame.in_double else ch)
            frame.first_in_quote = False
        elif ch == "\\" and not frame.in_single:
            escaped = True
            frame.first_in_quote = False
            out.append("x" if frame.in_double else ch)
        elif not frame.in_single and ch == "$" and idx + 1 < len(line) and line[idx + 1] == "(":
            lead = "$" if at_top and (not frame.in_double or frame.first_in_quote) else "x"
            frame.first_in_quote = False
            stack.append(_ShQuoteFrame(paren_depth=1))
            out.append(lead)
            out.append("(" if at_top and not frame.in_double else "x")
            idx += 2
            continue
        elif not at_top and not frame.in_single and not frame.in_double and ch == "(":
            frame.paren_depth += 1
            out.append("x")
        elif not at_top and not frame.in_single and not frame.in_double and ch == ")":
            frame.paren_depth -= 1
            if frame.paren_depth == 0:
                stack.pop()
                out.append(")" if len(stack) == 1 and not stack[-1].in_double else "x")
            else:
                out.append("x")
        elif ch == "'" and not frame.in_double:
            frame.in_single = not frame.in_single
            frame.first_in_quote = frame.in_single
            out.append(ch if at_top else "x")
        elif ch == '"' and not frame.in_single:
            frame.in_double = not frame.in_double
            frame.first_in_quote = frame.in_double
            out.append(ch if at_top else "x")
        # POSIX shell starts a comment at `#` only at token start outside quotes and `$(...)` command substitutions.
        elif ch == "#" and at_top and not frame.in_single and not frame.in_double and (idx == 0 or line[idx - 1] in " \t;|&("):
            return "".join(out), line[idx:]
        elif not at_top or frame.in_single or frame.in_double:
            # Keep the first char of top-level quotes so `source "${VAR}"`/`source "./x"` retain their anchor prefix.
            out.append(ch if at_top and frame.first_in_quote else "x")
            frame.first_in_quote = False
        else:
            out.append(ch)
        idx += 1
    return "".join(out), ""


def _run_command_error(cmd: list[str], cwd: Path, fail_label: str) -> str | None:
    """Run `cmd` inside `cwd` and return a formatted diagnostic on non-zero exit, or `None`."""
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        msg = (proc.stdout + "\n" + proc.stderr).strip()
        return f"{fail_label} failed:\n{msg}"
    return None


def check_shell_file(path: Path, root_dir: Path) -> list[str]:
    """Validate syntax, `shellcheck -x`, strict mode, headers, and CWD safety on one `.sh` file."""
    resolved_root = root_dir.resolve()
    resolved_path = path.resolve()
    rel = relativize_path(resolved_path, resolved_root)
    text = resolved_path.read_text(encoding="utf-8")
    lines = text.splitlines()
    errors: list[str] = []

    head = "\n".join(lines[:SH_HEADER_SCAN_LINES])
    if not SH_STRICT_MODE_RE.search(head):
        errors.append(f"[{rel}:1] Missing 'set -euo pipefail' strict safety header")
    if "Purpose:" not in head or "Usage:" not in head:
        errors.append(f"[{rel}:1] Missing top contract header containing 'Purpose:' and 'Usage:'")

    for lineno, line in enumerate(lines, start=1):
        code_line, comment_part = _split_sh_code_and_comment(line)
        if (m := SH_FUNC_RE.match(code_line)) and not _has_preceding_comment(lines, lineno):
            fn_name = m.group(1) or m.group(2)
            errors.append(f"[{rel}:{lineno}] Missing doc comment immediately above shell function '{fn_name}'")
        if sc_m := SHELLCHECK_RE.search(comment_part):
            _, _, inline_reason = sc_m.group(1).partition("#")
            if not inline_reason.strip() and not _has_preceding_comment(lines, lineno):
                errors.append(f"[{rel}:{lineno}] Unexplained '# shellcheck' directive; document why above it")
        if CWD_SOURCE_RE.search(code_line):
            errors.append(f"[{rel}:{lineno}] CWD-fragile 'source'/'.' command; resolve path from BASH_SOURCE[0]")

    if err := _run_command_error(["bash", "-n", str(resolved_path)], resolved_root, f"[{rel}] bash -n"):
        errors.append(err)

    sc_bin = shutil.which("shellcheck")
    if not sc_bin:
        errors.append(f"[{rel}] Missing required linter 'shellcheck' on PATH")
    # Run `shellcheck -x` from the script's parent directory so relative `# shellcheck source=...` hints resolve.
    elif err := _run_command_error([sc_bin, "-x", str(resolved_path)], resolved_path.parent, f"[{rel}] shellcheck -x"):
        errors.append(err)
    return errors


def _rtl_search_dirs(path: Path, root_dir: Path) -> list[Path]:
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
        # Scan stripped SV control tokens left-to-right so `for (...; ...)`, `end else begin`,
        # `end else if (...)`, immediate-assertion `else`, nested unbraced `if`/`else`, and generate `else` are exact.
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
                _has_code_gate_exemption(lines, start_lineno, "allow-long-block", comment_prefixes=("//", "/*"))
                or _has_code_gate_exemption(lines, start_lineno, "allow-long-dispatch", comment_prefixes=("//", "/*"))
            ):
                errors.append(
                    f"[{rel}:{start_lineno}] SystemVerilog '{m.group(1)}' block is {length} lines "
                    f"(limit {MAX_HDL_BLOCK_LINES}; split or add '// code-gate: allow-long-block (<reason>)')"
                )
            # Advance past the 0-based inclusive `end_idx` to the next uninspected line.
            idx = end_idx + 1
            continue
        idx += 1


def _check_c_functions_and_headers(
    path: Path, lines: list[str], rel: Path, root_dir: Path, errors: list[str]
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
        # `end` is 1-based inclusive and `idx` is 0-based start, so `end - idx` is exact LOC span.
        if end - idx > MAX_FUNC_LINES and not _has_code_gate_exemption(
            lines, idx + 1, "allow-long-dispatch", comment_prefixes=("//", "/*")
        ):
            errors.append(
                f"[{rel}:{idx + 1}] C function '{fn_name}' is {end - idx} lines "
                f"(limit {MAX_FUNC_LINES}; split or add '// code-gate: allow-long-dispatch (<reason>)')"
            )
        idx = end

    if is_header or any(_line_has_code_gate(ln, "allow-target-compiler") for ln in lines[:C_EXEMPT_SCAN_LINES]):
        return
    c_bin = shutil.which("gcc") or shutil.which("clang")
    if not c_bin:
        errors.append(f"[{rel}] Missing required C compiler ('gcc' or 'clang') on PATH")
    elif err := _run_command_error(
        [c_bin, "-fsyntax-only", "-Wall", "-Wextra", "-Werror", f"-I{resolved_path.parent}", str(resolved_path)],
        root_dir,
        f"[{rel}] {Path(c_bin).name} -fsyntax-only",
    ):
        errors.append(err)


def check_rtl_or_c_file(path: Path, root_dir: Path) -> list[str]:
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
        _check_c_functions_and_headers(resolved_path, lines, rel, resolved_root, errors)
        return errors
    if suf not in SV_EXTS:
        return errors

    for lineno, line in enumerate(lines, start=1):
        if VERILATOR_LINT_OFF_RE.search(line) and not _has_preceding_comment(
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

    verilator_bin = shutil.which("verilator") or (
        str(p) if (p := resolved_root / TOOLS_VERILATOR).is_file() else None
    )
    if not verilator_bin:
        errors.append(f"[{rel}] Missing required RTL linter 'verilator' on PATH or {TOOLS_VERILATOR.parent}")
    else:
        inc_flags: list[str] = []
        for sdir in _rtl_search_dirs(resolved_path, resolved_root):
            inc_flags.extend(["-y", str(sdir), f"-I{sdir}"])
        if err := _run_command_error(
            [verilator_bin, "--lint-only", "-Wall", *inc_flags, str(resolved_path)],
            resolved_root,
            f"[{rel}] verilator --lint-only",
        ):
            errors.append(err)
    return errors


def _run_uv_tool(
    tool: str,
    uv_with: tuple[str, ...] | list[str],
    tool_args: list[str],
    py_files: list[Path],
    root_dir: Path,
    *,
    missing_label: str,
    fail_label: str,
    prefer_uv: bool = False,
    direct_extra_args: list[str] | None = None,
) -> list[str]:
    """Run `tool` directly or via `uv run --with ...` across `py_files`."""
    if not py_files:
        return []
    resolved_root = root_dir.resolve()
    targets = [str(p.resolve()) for p in py_files]
    tool_bin = shutil.which(tool)
    uv_bin = shutil.which("uv")
    if uv_bin and (prefer_uv or not tool_bin):
        with_flags = [flag for pkg in uv_with for flag in ("--with", pkg)]
        cmd = [uv_bin, "run", *with_flags, tool, *tool_args, *targets]
    elif tool_bin:
        cmd = [tool_bin, *tool_args, *(direct_extra_args or []), *targets]
    else:
        return [f"Missing required {missing_label} '{tool}' (or 'uv') on PATH"]

    err = _run_command_error(cmd, resolved_root, fail_label)
    return [err] if err else []


def _run_ruff(py_files: list[Path], root_dir: Path) -> list[str]:
    """Run `ruff check` across `py_files`, using direct binary or `uv run --with ruff`."""
    return _run_uv_tool(
        "ruff", ("ruff",), ["check"], py_files, root_dir, missing_label="linter", fail_label="ruff check"
    )


def _run_mypy(py_files: list[Path], root_dir: Path) -> list[str]:
    """Run `mypy` with reproducible stubs (`uv` preferred; `.tools/.venv` fallback for direct binary)."""
    resolved_root = root_dir.resolve()
    venv_py = resolved_root / TOOLS_VENV_PYTHON
    direct_extra = ["--python-executable", str(venv_py)] if venv_py.is_file() else []
    return _run_uv_tool(
        "mypy",
        MYPY_UV_PACKAGES,
        ["--ignore-missing-imports", "--no-error-summary"],
        py_files,
        resolved_root,
        missing_label="type-checker",
        fail_label="mypy type check",
        prefer_uv=True,
        direct_extra_args=direct_extra,
    )


def run_checks(
    root_dir: Path | None = None, explicit: list[str] | None = None, *, run_mypy: bool = True
) -> tuple[list[str], int]:
    """Run all language quality checks and return `(errors, file_count)`."""
    resolved_root = resolve_root(root_dir, ROOT_DIR)
    files, errors = collect_target_files(resolved_root, explicit)
    py_files: list[Path] = []

    for path in files:
        suf = path.suffix.lower()
        if suf == ".py":
            py_files.append(path)
            errors.extend(check_python_file(path, resolved_root))
        elif suf == ".sh":
            errors.extend(check_shell_file(path, resolved_root))
        elif suf in RTL_OR_C_EXTS:
            errors.extend(check_rtl_or_c_file(path, resolved_root))

    errors.extend(_run_ruff(py_files, resolved_root))
    if run_mypy:
        errors.extend(_run_mypy(py_files, resolved_root))
    return errors, len(files)


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for repo-wide static code quality verification."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("files", nargs="*", help="Optional explicit source files to check.")
    parser.add_argument("--no-mypy", action="store_true", help="Skip mypy type-checking pass.")
    # Default `argv=None` to `[]` rather than `sys.argv[1:]` so direct in-process test calls ignore pytest flags.
    args = parser.parse_args([] if argv is None else argv)
    errors, count = run_checks(ROOT_DIR, args.files or None, run_mypy=not args.no_mypy)
    if errors:
        return print_error_list("Code quality gate FAILED:", errors)
    checks = "docstring, modularity, and lint" if args.no_mypy else "docstring, modularity, type, and lint"
    print(f"OK: Verified {count} code/script file(s) with 100% {checks} compliance.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
