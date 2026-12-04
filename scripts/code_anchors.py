#!/usr/bin/env python3
"""AST- and parser-driven source symbol & statement-span resolver for Apex.

Purpose:
  Stable public facade re-exporting `lib.anchors` (`AnchorError`, `extract_symbols`,
  `resolve_anchor`, `find_matching_brace_end`, `match_c_function_header`) for
  `sync_book.py`, `check_book.py`, and `check_code.py`.

Usage:
  from code_anchors import AnchorError, extract_symbols, resolve_anchor

Invariants:
  - Returned line numbers are always 1-indexed and inclusive (`1 <= start <= end`).
  - Ambiguous or missing symbols/statement patterns raise `AnchorError` with context.
"""

from __future__ import annotations

from lib.anchors import (
    C_SIG_LOOKAHEAD,
    AnchorError,
    extract_symbols,
    find_matching_brace_end,
    match_c_function_header,
    resolve_anchor,
)

__all__ = [
    "C_SIG_LOOKAHEAD",
    "AnchorError",
    "extract_symbols",
    "find_matching_brace_end",
    "match_c_function_header",
    "resolve_anchor",
]
