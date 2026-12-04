"""Shared code-quality thresholds, regexes, pragma-exemption checks, and file collection.

Purpose:
  Centralize language lint constants, `code-gate` exemption parsing, contiguous
  comment-block walking, target file collection, and subprocess error capture.

Usage:
  from lib.code_lint.config import collect_target_files, has_code_gate_exemption

Invariants:
  - Pure stdlib-only with zero PyYAML or third-party dependencies.
"""

from __future__ import annotations

import os
import re
import subprocess
from collections.abc import Callable
from pathlib import Path

from lib.enums import CodeGate

ASM_EXTS = {".s"}
C_EXTS = {".h", ".c"}
SV_EXTS = {".sv", ".svh", ".v"}
SV_SOURCE_EXTS = {".sv", ".v"}
RTL_OR_C_EXTS = SV_EXTS | C_EXTS | ASM_EXTS
SUPPORTED_EXTS = {".py", ".sh"} | RTL_OR_C_EXTS
IGNORED_PARTS = {".tools", "sim_build", ".venv", "dist", "node_modules", ".git", "__pycache__"}

MAX_FUNC_LINES = 80
MAX_HDL_BLOCK_LINES = 80
MAX_RETURN_TUPLE_ITEMS = 2
CONTRACT_HEADER_SCAN_LINES = 45
SH_HEADER_SCAN_LINES = 40
C_GUARD_SCAN_LINES = 50
C_EXEMPT_SCAN_LINES = 45

TOOLS_VERILATOR = Path(".tools/oss-cad-suite/bin/verilator")
TOOLS_VENV_PYTHON = Path(".tools/.venv/bin/python")
MYPY_UV_PACKAGES = ("mypy", "types-PyYAML", "pytest", "cocotb")

_CODE_GATE_ALTS = "|".join(re.escape(g.value) for g in CodeGate)
CODE_GATE_RE = re.compile(rf"(?:#|//)\s*code-gate:\s*({_CODE_GATE_ALTS})\s*\(([^)]+)\)")
PRAGMA_RE = re.compile(r"#\s*(?:ruff:\s*noqa|noqa|type:\s*ignore)\b")
NOQA_EXPLAINED_RE = re.compile(r"#\s*(?:ruff:\s*noqa|noqa|type:\s*ignore)\b[^\n]*?(?:—|--|-)\s+\S+")
SHELLCHECK_RE = re.compile(r"#\s*shellcheck\s+([^\n]+)")
VERILATOR_LINT_RE = re.compile(r"(?://|/\*)\s*verilator\s+lint_(?:off|on)\b")
VERILATOR_LINT_OFF_RE = re.compile(r"(?://|/\*)\s*verilator\s+lint_off\b")

SH_STRICT_MODE_RE = re.compile(r"^\s*set\s+-euo\s+pipefail\b", re.MULTILINE)
SH_FUNC_RE = re.compile(
    r"^\s*(?:function\s+([A-Za-z_]\w*)(?:\s*\(\s*\))?|([A-Za-z_]\w*)\s*\(\s*\))\s*(?:\{|$)"
)
CWD_SOURCE_RE = re.compile(
    r"(?:^|[;&|{(!]|(?:^|;;|\bin)\s*\(?[^\s();&|]+(?:\s*\|\s*[^\s();&|]+)*\))\s*"
    r"(?:(?:then|do|else|if|elif)\s+)?(?:source|\.)\s+(?:--\s+)?"
    r"(?:'(?!/)[^']|\"(?![/$])[^\"]|(?!(?:--\s|[/$~<'\"]))\S)"
)
SV_PORT_DECL_RE = re.compile(r"\b(?:input|output|inout)\b")
SV_ALWAYS_RE = re.compile(r"^\s*(always(?:_ff|_comb|_latch)?)\b")
SV_STRIP_LINE_RE = re.compile(r'/\*.*?\*/|//.*$|"(?:\\.|[^"\\])*"')
SV_ELSE_RE = re.compile(r"^\s*else\b")
SV_SCAN_TOKEN_RE = re.compile(
    r"\b(?:begin|end|case|casex|casez|endcase|if|else|assert|assume)\b|[();]"
)
PRAGMA_ONCE_RE = re.compile(r"^\s*#\s*pragma\s+once\b", re.MULTILINE)
C_HEADER_GUARD_RE = re.compile(
    r"^\s*#\s*ifndef\s+(\w+)\b.*?^\s*#\s*define\s+\1\b", re.MULTILINE | re.DOTALL
)


def _scan_dir_targets(base: Path, seen: set[Path]) -> None:
    """Walk `base` pruning `IGNORED_PARTS` and collect supported source files into `seen`."""
    for cur_root, dirs, files in os.walk(base):
        dirs[:] = sorted(d for d in dirs if d not in IGNORED_PARTS)
        for name in sorted(files):
            path = Path(cur_root) / name
            if path.suffix.lower() in SUPPORTED_EXTS:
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
                _scan_dir_targets(p, seen)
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
            _scan_dir_targets(base, seen)
    return sorted(seen), []


def line_has_code_gate(line: str, gate_name: str) -> bool:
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


def has_code_gate_exemption(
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
            # Inspect tokenized comments on Python files so string literals cannot bypass gates.
            if py_comments is not None:
                candidates: tuple[str, ...] | list[str] = py_comments.get(ln, ())
            elif 1 <= ln <= len(lines):
                candidates = (lines[ln - 1],)
            else:
                candidates = ()
            if any(line_has_code_gate(text, gate_name) for text in candidates):
                return True
    idx = min(start_lineno - 2, len(lines) - 1)
    while idx >= 0 and (comment := _preceding_comment_text(lines, idx, py_comments, comment_prefixes)) is not None:
        if line_has_code_gate(comment, gate_name):
            return True
        idx -= 1
    return False


def has_preceding_comment(
    lines: list[str],
    lineno: int,
    py_comments: dict[int, list[str]] | None = None,
    comment_prefixes: tuple[str, ...] = ("#",),
) -> bool:
    """Return True if a contiguous non-empty, non-shebang, non-pragma comment precedes 1-based `lineno`."""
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


def run_command_error(
    cmd: list[str],
    cwd: Path,
    fail_label: str,
    *,
    run_fn: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> str | None:
    """Run `cmd` inside `cwd` and return a formatted diagnostic on non-zero exit, or `None`."""
    proc = (run_fn or subprocess.run)(cmd, cwd=cwd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        msg = (proc.stdout + "\n" + proc.stderr).strip()
        return f"{fail_label} failed:\n{msg}"
    return None
