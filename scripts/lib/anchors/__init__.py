"""AST- and parser-driven source symbol and statement-span extraction library.

Purpose:
  Resolve exact 1-indexed `(start_line, end_line)` spans inside Python, SystemVerilog,
  C/Header/Assembly, and Shell source files without `#region` pollution.

Usage:
  from lib.anchors import AnchorError, extract_symbols, resolve_anchor

Invariants:
  - Returned line numbers are always 1-indexed and inclusive (`1 <= start <= end`).
  - Ambiguous or missing symbols/statement patterns raise `AnchorError` with context.
"""

from lib.anchors.extract import (
    C_SIG_LOOKAHEAD,
    AnchorError,
    extract_symbols,
    find_matching_brace_end,
    match_c_function_header,
)
from lib.anchors.resolve import resolve_anchor

__all__ = [
    "C_SIG_LOOKAHEAD",
    "AnchorError",
    "extract_symbols",
    "find_matching_brace_end",
    "match_c_function_header",
    "resolve_anchor",
]
