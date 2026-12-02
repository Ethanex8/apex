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
  python3 scripts/check_code.py path/to/file1.py path/to/file2.sv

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
from pathlib import Path

from _common import ROOT_DIR, print_error_list, relativize_path, resolve_root
from code_anchors import AnchorError, find_matching_brace_end, match_c_function_header

IGNORED_PARTS = {".git", ".tools", ".venv", "__pycache__", "node_modules", "dist", "sim_build"}
SUPPORTED_EXTS = {".py", ".sh", ".sv", ".v", ".svh", ".c", ".h", ".s"}
MAX_FUNC_LINES = 80
MAX_HDL_BLOCK_LINES = 80
MAX_RETURN_TUPLE_ITEMS = 2
SH_HEADER_SCAN_LINES = 40
C_GUARD_SCAN_LINES = 50
C_EXEMPT_SCAN_LINES = 45
CONTRACT_HEADER_SCAN_LINES = 45

CODE_GATE_RE = re.compile(
    r"(?:#|//)\s*code-gate:\s*"
    r"(allow-long-dispatch|allow-long-block|allow-tuple-return|allow-local-import|"
    r"allow-compound-assert|allow-target-compiler|allow-tautology)"
    r"\s*\(([^)]+)\)"
)
PRAGMA_RE = re.compile(r"#\s*(?:ruff:\s*noqa|noqa|type:\s*ignore)\b")
NOQA_EXPLAINED_RE = re.compile(r"#\s*(?:ruff:\s*noqa|noqa|type:\s*ignore)\b[^\n]*?(?:—|--|-)\s+\S+")
SH_FUNC_RE = re.compile(r"^\s*(?:function\s+)?([A-Za-z_]\w*)\s*\(\s*\)\s*\{")
SHELLCHECK_RE = re.compile(r"#\s*shellcheck\s+([^\n]+)")
CWD_SOURCE_RE = re.compile(r"(?:(?:^|[;&|])\s*)(?:source|\.)\s+\.")
ENV_FILE_VAR_TOKEN = '"${ENV_FILE}"'  # Generated runtime env script built dynamically by setup_tools.sh
SV_PORT_DECL_RE = re.compile(r"\b(?:input|output|inout)\b")
SV_ALWAYS_RE = re.compile(r"^\s*(always(?:_ff|_comb|_latch)?)\b")
SV_STRIP_LINE_RE = re.compile(r'/\*.*?\*/|//.*$|"(?:\\.|[^"\\])*"')
SV_BEGIN_RE = re.compile(r"\bbegin\b")
SV_END_RE = re.compile(r"\bend\b")
SV_CASE_RE = re.compile(r"\b(?:case|casex|casez)\b")
SV_ENDCASE_RE = re.compile(r"\bendcase\b")
C_HEADER_GUARD_RE = re.compile(r"#ifndef\s+\w+.*?#define\s+\w+", re.DOTALL)


def collect_target_files(
    root_dir: Path, explicit: list[str] | None = None
) -> tuple[list[Path], list[str]]:
    """Return `(valid_paths, errors)` under `scripts/` and `systems/` or explicit CLI paths."""
    if explicit:
        paths: list[Path] = []
        errors: list[str] = []
        for raw in explicit:
            p = Path(raw).resolve()
            if not p.is_file():
                errors.append(f"Target file does not exist: '{raw}'")
            elif p.suffix.lower() not in SUPPORTED_EXTS:
                errors.append(f"Unsupported file extension '{p.suffix}' for '{raw}'")
            else:
                paths.append(p)
        return paths, errors

    candidates: list[Path] = []
    for folder in ("scripts", "systems"):
        base = root_dir / folder
        if not base.exists():
            continue
        for path in base.rglob("*"):
            if not path.is_file() or path.suffix.lower() not in SUPPORTED_EXTS:
                continue
            rel_parts = path.relative_to(root_dir).parts
            if any(part in IGNORED_PARTS for part in rel_parts):
                continue
            candidates.append(path.resolve())
    return sorted(candidates), []


def _line_has_code_gate(line: str, gate_name: str) -> bool:
    """Return True if `line` carries a reasoned `code-gate: <gate_name> (<reason>)` directive."""
    return (
        (m := CODE_GATE_RE.search(line)) is not None
        and m.group(1) == gate_name
        and bool(m.group(2).strip())
    )


def _has_code_gate_exemption(
    lines: list[str], start_lineno: int, gate_name: str, allow_inline: bool = False
) -> bool:
    """Return True if a `#`/`// code-gate: <gate_name> (<reason>)` precedes `start_lineno`."""
    if allow_inline and 1 <= start_lineno <= len(lines) and _line_has_code_gate(lines[start_lineno - 1], gate_name):
        return True
    # Convert 1-indexed `start_lineno` to the 0-indexed line immediately preceding it.
    idx = start_lineno - 2
    while idx >= 0 and not lines[idx].strip():
        idx -= 1
    while idx >= 0 and lines[idx].lstrip().startswith(("#", "//")):
        if _line_has_code_gate(lines[idx], gate_name):
            return True
        idx -= 1
    return False


def _has_preceding_comment(lines: list[str], zero_idx: int) -> bool:
    """Return True if a non-shebang, non-pragma `#`/`//` doc comment precedes `zero_idx`."""
    idx = zero_idx - 1
    while idx >= 0 and not lines[idx].strip():
        idx -= 1
    if idx < 0:
        return False
    stripped = lines[idx].lstrip()
    if (
        stripped.startswith("#!")
        or PRAGMA_RE.match(stripped)
        or SHELLCHECK_RE.match(stripped)
        or "verilator lint_off" in stripped
    ):
        return False
    return stripped.startswith(("#", "//"))


def _check_python_pragmas(text: str, lines: list[str], rel: Path, errors: list[str]) -> None:
    """Scan Python `COMMENT` tokens so unexplained `# noqa` / `# type: ignore` fail fast."""
    for tok in tokenize.generate_tokens(io.StringIO(text).readline):
        if tok.type != tokenize.COMMENT:
            continue
        ln_num = tok.start[0]
        if (
            PRAGMA_RE.search(tok.string)
            and not NOQA_EXPLAINED_RE.search(tok.string)
            and not _has_preceding_comment(lines, ln_num - 1)
        ):
            errors.append(
                f"[{rel}:{ln_num}] Unexplained '# noqa'/'# type: ignore' pragma; add '— <reason>'"
            )


def _large_return_tuple_arity(ret_node: ast.expr | None) -> int | None:
    """Return element count if `ret_node` contains a positional `tuple[...]` exceeding `MAX_RETURN_TUPLE_ITEMS`."""
    if ret_node is None:
        return None
    for sub in ast.walk(ret_node):
        if not isinstance(sub, ast.Subscript) or not isinstance(sub.slice, ast.Tuple):
            continue
        is_tuple = (isinstance(sub.value, ast.Name) and sub.value.id in {"tuple", "Tuple"}) or (
            isinstance(sub.value, ast.Attribute) and sub.value.attr in {"tuple", "Tuple"}
        )
        if is_tuple and len(sub.slice.elts) > MAX_RETURN_TUPLE_ITEMS:
            return len(sub.slice.elts)
    return None


def _is_tautological_assert(test_node: ast.expr) -> bool:
    """Return True when a test assertion checks only constant literals (`assert True`, `assert 1 == 1`)."""
    if isinstance(test_node, ast.Constant):
        return True
    if isinstance(test_node, ast.Compare) and isinstance(test_node.left, ast.Constant):
        return all(isinstance(comp, ast.Constant) for comp in test_node.comparators)
    return False


def _check_python_function(
    node: ast.FunctionDef | ast.AsyncFunctionDef, lines: list[str], rel: Path, errors: list[str]
) -> None:
    """Enforce docstring, length cap, and return-tuple clarity on a Python function or method."""
    if not ast.get_docstring(node):
        errors.append(f"[{rel}:{node.lineno}] Missing docstring on function '{node.name}'")
    first_ln = min([d.lineno for d in node.decorator_list] + [node.lineno])
    end_ln = node.end_lineno or node.lineno
    length = end_ln - node.lineno + 1
    if length > MAX_FUNC_LINES and not _has_code_gate_exemption(lines, first_ln, "allow-long-dispatch"):
        errors.append(
            f"[{rel}:{node.lineno}] Function '{node.name}' is {length} lines "
            f"(limit {MAX_FUNC_LINES}; split or add '# code-gate: allow-long-dispatch (<reason>)')"
        )
    if (arity := _large_return_tuple_arity(node.returns)) is not None and not _has_code_gate_exemption(
        lines, first_ln, "allow-tuple-return"
    ):
        errors.append(
            f"[{rel}:{node.lineno}] Function '{node.name}' returns a {arity}-item positional tuple "
            f"(limit {MAX_RETURN_TUPLE_ITEMS}); return a @dataclass or NamedTuple"
        )


def _check_function_local_imports(
    fn_node: ast.FunctionDef | ast.AsyncFunctionDef,
    lines: list[str],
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
        if key in seen_imports or _has_code_gate_exemption(lines, sub.lineno, "allow-local-import", allow_inline=True):
            continue
        seen_imports.add(key)
        errors.append(
            f"[{rel}:{sub.lineno}] Local import inside function; move to module top "
            "or add '# code-gate: allow-local-import (<reason>)'"
        )


def _check_test_assert(node: ast.Assert, lines: list[str], rel: Path, errors: list[str]) -> None:
    """Enforce single-invariant and non-tautological assertions inside `test_*.py` files."""
    if (
        isinstance(node.test, ast.BoolOp)
        and isinstance(node.test.op, ast.And)
        and not _has_code_gate_exemption(lines, node.lineno, "allow-compound-assert", allow_inline=True)
    ):
        errors.append(
            f"[{rel}:{node.lineno}] Compound 'assert ... and ...' in test file; "
            "split into one invariant per assert"
        )
    elif _is_tautological_assert(node.test) and not _has_code_gate_exemption(
        lines, node.lineno, "allow-tautology", allow_inline=True
    ):
        errors.append(
            f"[{rel}:{node.lineno}] Tautological constant assert in test file; assert a real computed invariant"
        )


def check_python_file(path: Path, root_dir: Path) -> list[str]:
    """Validate AST docstrings, function lengths, tuple returns, imports, and test asserts."""
    rel = relativize_path(path, root_dir)
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    errors: list[str] = []

    try:
        tree = ast.parse(text)
    except SyntaxError as exc:
        return [f"[{rel}:{exc.lineno}] Python syntax error: {exc.msg}"]

    if not ast.get_docstring(tree):
        errors.append(f"[{rel}:1] Missing module docstring")

    seen_imports: set[tuple[int, int]] = set()
    is_test_file = path.name.startswith("test_")
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and not ast.get_docstring(node):
            errors.append(f"[{rel}:{node.lineno}] Missing docstring on class '{node.name}'")
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            _check_python_function(node, lines, rel, errors)
            _check_function_local_imports(node, lines, rel, seen_imports, errors)
        elif is_test_file and isinstance(node, ast.Assert):
            _check_test_assert(node, lines, rel, errors)

    _check_python_pragmas(text, lines, rel, errors)
    return errors


def check_shell_file(path: Path, root_dir: Path) -> list[str]:
    """Validate syntax, `shellcheck -x`, strict mode, headers, and CWD safety on one `.sh` file."""
    rel = relativize_path(path, root_dir)
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    errors: list[str] = []

    head = "\n".join(lines[:SH_HEADER_SCAN_LINES])
    if "set -euo pipefail" not in head:
        errors.append(f"[{rel}:1] Missing 'set -euo pipefail' strict safety header")
    if "Purpose:" not in head or "Usage:" not in head:
        errors.append(f"[{rel}:1] Missing top contract header containing 'Purpose:' and 'Usage:'")

    for idx, line in enumerate(lines, start=1):
        if (m := SH_FUNC_RE.match(line)) and not _has_preceding_comment(lines, idx - 1):
            errors.append(f"[{rel}:{idx}] Missing doc comment immediately above shell function '{m.group(1)}'")
        if sc_m := SHELLCHECK_RE.search(line):
            _, _, inline_reason = sc_m.group(1).partition("#")
            if not inline_reason.strip() and not _has_preceding_comment(lines, idx - 1):
                errors.append(f"[{rel}:{idx}] Unexplained '# shellcheck' directive; document why above it")
        if (
            CWD_SOURCE_RE.search(line)
            and ENV_FILE_VAR_TOKEN not in line
            and not line.lstrip().startswith("#")
        ):
            errors.append(f"[{rel}:{idx}] CWD-fragile 'source .' hint/command; resolve path from BASH_SOURCE[0]")

    bash_chk = subprocess.run(["bash", "-n", str(path)], capture_output=True, text=True, check=False)
    if bash_chk.returncode != 0:
        errors.append(f"[{rel}] bash -n failed: {bash_chk.stderr.strip()}")

    sc_bin = shutil.which("shellcheck")
    if not sc_bin:
        errors.append(f"[{rel}] Missing required linter 'shellcheck' on PATH")
    else:
        sc = subprocess.run(
            [sc_bin, "-x", str(path)],
            cwd=path.parent,
            capture_output=True,
            text=True,
            check=False,
        )
        if sc.returncode != 0:
            errors.append(f"[{rel}] shellcheck -x failed:\n{sc.stdout.strip() or sc.stderr.strip()}")
    return errors


def _rtl_search_dirs(path: Path) -> list[Path]:
    """Return unique RTL search directories (`-y`/`-I`) covering sibling hardware modules."""
    rtl_root = path.parent
    for parent in path.parents:
        if parent.name == "rtl":
            rtl_root = parent
            break
        if (candidate := parent / "rtl").is_dir():
            rtl_root = candidate
            break
    dirs = [path.parent]
    if rtl_root not in dirs:
        dirs.append(rtl_root)
    for candidate in sorted(rtl_root.rglob("*")):
        if candidate.is_dir() and candidate not in dirs:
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
    cur = SV_STRIP_LINE_RE.sub("", cur)
    if "/*" in cur:
        cur, _, _ = cur.partition("/*")
        in_block_comment = True
    return cur, in_block_comment


def _check_sv_always_blocks(lines: list[str], rel: Path, errors: list[str]) -> None:
    """Enforce `<= MAX_HDL_BLOCK_LINES` cap on SystemVerilog `always*` blocks."""
    idx = 0
    in_block_comment = False
    while idx < len(lines):
        top_code, in_block_comment = _strip_sv_comments_and_strings(lines[idx], in_block_comment)
        if m := SV_ALWAYS_RE.match(top_code):
            start = idx + 1
            depth = 0
            paren_depth = 0
            saw_block = False
            end = start
            inner_comment = in_block_comment
            for j in range(idx, len(lines)):
                code_part, inner_comment = (
                    (top_code, in_block_comment) if j == idx else _strip_sv_comments_and_strings(lines[j], inner_comment)
                )
                paren_depth += code_part.count("(") - code_part.count(")")
                opens = len(SV_BEGIN_RE.findall(code_part)) + len(SV_CASE_RE.findall(code_part))
                closes = len(SV_END_RE.findall(code_part)) + len(SV_ENDCASE_RE.findall(code_part))
                if opens:
                    saw_block = True
                depth += opens - closes
                end = j + 1
                if saw_block and depth <= 0:
                    break
                if not saw_block and paren_depth <= 0 and ";" in code_part:
                    break
            in_block_comment = inner_comment
            length = end - start + 1
            if length > MAX_HDL_BLOCK_LINES and not (
                _has_code_gate_exemption(lines, start, "allow-long-block")
                or _has_code_gate_exemption(lines, start, "allow-long-dispatch")
            ):
                errors.append(
                    f"[{rel}:{start}] SystemVerilog '{m.group(1)}' block is {length} lines "
                    f"(limit {MAX_HDL_BLOCK_LINES}; split or add '// code-gate: allow-long-block (<reason>)')"
                )
            idx = end
            continue
        idx += 1


def _check_c_functions_and_headers(path: Path, lines: list[str], rel: Path, errors: list[str]) -> None:
    """Check `.h` include guards, `<= 80`-line C functions, and `gcc`/`clang` syntax on `.c`."""
    head = "\n".join(lines[:C_GUARD_SCAN_LINES])
    if path.suffix.lower() == ".h":
        has_guard = "#pragma once" in head or bool(C_HEADER_GUARD_RE.search(head))
        if not has_guard:
            errors.append(f"[{rel}:1] C header missing include guard ('#pragma once' or '#ifndef ... #define ...')")
        return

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
        if end - idx > MAX_FUNC_LINES and not _has_code_gate_exemption(lines, idx + 1, "allow-long-dispatch"):
            errors.append(
                f"[{rel}:{idx + 1}] C function '{fn_name}' is {end - idx} lines "
                f"(limit {MAX_FUNC_LINES}; split or add '// code-gate: allow-long-dispatch (<reason>)')"
            )
        idx = end

    if any(_line_has_code_gate(ln, "allow-target-compiler") for ln in lines[:C_EXEMPT_SCAN_LINES]):
        return
    c_bin = shutil.which("gcc") or shutil.which("clang")
    if not c_bin:
        errors.append(f"[{rel}] Missing required C compiler ('gcc' or 'clang') on PATH")
    else:
        proc = subprocess.run(
            [c_bin, "-fsyntax-only", "-Wall", "-Wextra", f"-I{path.parent}", str(path)],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            errors.append(f"[{rel}] {Path(c_bin).name} -fsyntax-only failed:\n{proc.stderr.strip()}")


def check_rtl_or_c_file(path: Path, root_dir: Path) -> list[str]:
    """Validate contracts, guards, block lengths, and linters on `.sv`/`.v`/`.svh`/`.c`/`.h`/`.S`."""
    rel = relativize_path(path, root_dir)
    lines = path.read_text(encoding="utf-8").splitlines()
    errors: list[str] = []
    head = "\n".join(lines[:CONTRACT_HEADER_SCAN_LINES])
    if "Purpose:" not in head:
        errors.append(f"[{rel}:1] Missing top contract header containing 'Purpose:'")

    for idx, line in enumerate(lines, start=1):
        if "verilator lint_off" in line and not _has_preceding_comment(lines, idx - 1):
            errors.append(f"[{rel}:{idx}] Unexplained 'verilator lint_off'; add comment explaining why")

    suf = path.suffix.lower()
    if suf in {".c", ".h"}:
        _check_c_functions_and_headers(path, lines, rel, errors)
        return errors
    if suf not in {".sv", ".v", ".svh"}:
        return errors

    if (
        suf in {".sv", ".v"}
        and SV_PORT_DECL_RE.search("\n".join(lines))
        and "Ports:" not in head
        and "Clock Domain" not in head
    ):
        errors.append(f"[{rel}:1] SystemVerilog module with ports missing 'Ports:' or 'Clock Domain' contract")
    _check_sv_always_blocks(lines, rel, errors)
    if suf == ".svh":
        return errors

    verilator_bin = shutil.which("verilator") or (
        str(p) if (p := root_dir / ".tools" / "oss-cad-suite" / "bin" / "verilator").is_file() else None
    )
    if not verilator_bin:
        errors.append(f"[{rel}] Missing required RTL linter 'verilator' on PATH or .tools/oss-cad-suite/bin")
    else:
        inc_flags: list[str] = []
        for sdir in _rtl_search_dirs(path):
            inc_flags.extend(["-y", str(sdir), f"-I{sdir}"])
        proc = subprocess.run(
            [verilator_bin, "--lint-only", "-Wall", *inc_flags, str(path)],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            errors.append(f"[{rel}] verilator --lint-only failed:\n{proc.stderr.strip()}")
    return errors


def _run_uv_tool(
    tool: str,
    uv_with: list[str],
    tool_args: list[str],
    py_files: list[Path],
    root_dir: Path,
    *,
    missing_label: str,
    fail_label: str,
) -> list[str]:
    """Run `tool` directly or via `uv run --with ...` across `py_files`."""
    if not py_files:
        return []
    targets = [str(p) for p in py_files]
    tool_bin = shutil.which(tool)
    if tool_bin:
        cmd = [tool_bin, *tool_args, *targets]
    elif uv_bin := shutil.which("uv"):
        with_flags = [flag for pkg in uv_with for flag in ("--with", pkg)]
        cmd = [uv_bin, "run", *with_flags, tool, *tool_args, *targets]
    else:
        return [f"Missing required {missing_label} '{tool}' (or 'uv') on PATH"]

    proc = subprocess.run(cmd, cwd=root_dir, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        msg = (proc.stdout + "\n" + proc.stderr).strip()
        return [f"{fail_label} failed:\n{msg}"]
    return []


def _run_ruff(py_files: list[Path], root_dir: Path) -> list[str]:
    """Run `ruff check` across `py_files`, using direct binary or `uv run --with ruff`."""
    return _run_uv_tool(
        "ruff", ["ruff"], ["check"], py_files, root_dir, missing_label="linter", fail_label="ruff check"
    )


def _run_mypy(py_files: list[Path], root_dir: Path) -> list[str]:
    """Run `mypy` static type checks across `py_files`, using direct binary or `uv`."""
    return _run_uv_tool(
        "mypy",
        ["mypy", "types-PyYAML", "pytest"],
        ["--ignore-missing-imports", "--no-error-summary"],
        py_files,
        root_dir,
        missing_label="type-checker",
        fail_label="mypy type check",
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
        elif suf in {".sv", ".v", ".svh", ".c", ".h", ".s"}:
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
    args = parser.parse_args([] if argv is None else argv)
    errors, count = run_checks(ROOT_DIR, args.files or None, run_mypy=not args.no_mypy)
    if errors:
        return print_error_list("Code quality gate FAILED:", errors)
    print(f"OK: Verified {count} code/script file(s) with 100% docstring, modularity, type, and lint compliance.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
