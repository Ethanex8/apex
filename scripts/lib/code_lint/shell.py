"""Bash shell script quality gates (strict mode, quotes, CWD-safety, `shellcheck -x`).

Purpose:
  Validate `.sh` scripts carry strict mode (`set -euo pipefail`) and `Purpose:`/`Usage:`
  headers, doc comments on functions, explained `# shellcheck` directives, safe quoting
  across nested `$(...)`/`$((...))`, CWD-independent `source` calls, and `bash -n`/`shellcheck -x`.

Usage:
  from lib.code_lint.shell import check_shell_file, split_sh_code_and_comment

Invariants:
  - Pure stdlib-only with zero PyYAML or third-party dependencies.
"""

from __future__ import annotations

import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from lib.code_lint.config import (
    CWD_SOURCE_RE,
    SH_FUNC_RE,
    SH_HEADER_SCAN_LINES,
    SH_STRICT_MODE_RE,
    SHELLCHECK_RE,
    has_preceding_comment,
    run_command_error,
)
from lib.paths import relativize_path


@dataclass
class ShQuoteFrame:
    """Per-scope quote and parenthesis nesting state for `split_sh_code_and_comment`."""

    in_single: bool = False
    in_double: bool = False
    first_in_quote: bool = False
    paren_depth: int = 0


def split_sh_code_and_comment(line: str) -> tuple[str, str]:
    """Return `(masked_code, comment_suffix)` masking quoted text across `$(...)` while preserving top-level quote prefixes."""
    out: list[str] = []
    # Track one `ShQuoteFrame` per `$(...)` scope so nested quotes, subshells, and `$((...))` never invert outer state.
    stack: list[ShQuoteFrame] = [ShQuoteFrame()]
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
            stack.append(ShQuoteFrame(paren_depth=1))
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


def check_shell_file(
    path: Path,
    root_dir: Path,
    *,
    which_fn: Callable[[str], str | None] | None = None,
    run_fn: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> list[str]:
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
        code_line, comment_part = split_sh_code_and_comment(line)
        if (m := SH_FUNC_RE.match(code_line)) and not has_preceding_comment(lines, lineno):
            fn_name = m.group(1) or m.group(2)
            errors.append(f"[{rel}:{lineno}] Missing doc comment immediately above shell function '{fn_name}'")
        if sc_m := SHELLCHECK_RE.search(comment_part):
            _, _, inline_reason = sc_m.group(1).partition("#")
            if not inline_reason.strip() and not has_preceding_comment(lines, lineno):
                errors.append(f"[{rel}:{lineno}] Unexplained '# shellcheck' directive; document why above it")
        if CWD_SOURCE_RE.search(code_line):
            errors.append(f"[{rel}:{lineno}] CWD-fragile 'source'/'.' command; resolve path from BASH_SOURCE[0]")

    if err := run_command_error(["bash", "-n", str(resolved_path)], resolved_root, f"[{rel}] bash -n", run_fn=run_fn):
        errors.append(err)

    sc_bin = (which_fn or shutil.which)("shellcheck")
    if not sc_bin:
        errors.append(f"[{rel}] Missing required linter 'shellcheck' on PATH")
    # Run `shellcheck -x` from the script's parent directory so relative `# shellcheck source=...` hints resolve.
    elif err := run_command_error(
        [sc_bin, "-x", str(resolved_path)], resolved_path.parent, f"[{rel}] shellcheck -x", run_fn=run_fn
    ):
        errors.append(err)
    return errors
