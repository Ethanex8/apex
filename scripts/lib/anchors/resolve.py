"""Symbol, span, and bracketed statement-slice resolver for `code_anchors`.

Purpose:
  Evaluate anchor specifications (`sym`, `a..b`, `Scope["p1"]`, `Scope["p1".."p2"]`)
  against extracted file symbols to produce exact 1-indexed inclusive line ranges.

Usage:
  from lib.anchors.resolve import resolve_anchor

Invariants:
  - Enforces unique substring matches inside bracketed statement-slice selectors.
  - Rejects empty, malformed, or reversed (`start > end`) anchor spans with `AnchorError`.
"""

from __future__ import annotations

import re
from pathlib import Path

from lib.anchors.extract import AnchorError, extract_symbols

_SPAN_SPEC_RE = re.compile(
    r'^(?P<scope>[^\[\]]*?)\[\s*(?:(?P<q1>["\'])(?P<p1>(?:\\.|(?!(?P=q1)).)*)(?P=q1))\s*'
    r'(?:\.\.\s*(?:(?P<q2>["\'])(?P<p2>(?:\\.|(?!(?P=q2)).)*)(?P=q2))\s*)?\]$'
)


def _unescape_quoted(raw: str) -> str:
    """Decode backslash escapes inside bracketed statement-slice patterns."""
    return re.sub(r"\\(.)", r"\1", raw)


def _resolve_symbol_name(
    symbols: dict[str, tuple[int, int]], name: str, file_path: Path
) -> tuple[int, int]:
    """Look up a single symbol identifier, raising `AnchorError` if missing."""
    clean = name.strip().removesuffix("()")
    if clean not in symbols:
        raise AnchorError(f"Symbol '{clean}' not found in '{file_path}'")
    return symbols[clean]


def _resolve_bracketed_slice(
    file_path: Path,
    lines: list[str],
    symbols: dict[str, tuple[int, int]],
    scope: str,
    pat1_raw: str,
    pat2_raw: str | None,
) -> tuple[int, int]:
    """Resolve `Scope["pat1"]` or `Scope["pat1".."pat2"]` to unique line bounds."""
    scope_clean = scope.strip()
    if scope_clean:
        search_start, search_end = _resolve_symbol_name(symbols, scope_clean, file_path)
    else:
        search_start, search_end = 1, len(lines)

    pat1 = _unescape_quoted(pat1_raw)
    matches1 = [ln for ln in range(search_start, search_end + 1) if pat1 in lines[ln - 1]]
    if len(matches1) != 1:
        raise AnchorError(
            f"Pattern '{pat1}' inside '{scope_clean or file_path.name}' in '{file_path}' "
            f"matched {len(matches1)} lines (expected exactly 1)"
        )
    s_ln = matches1[0]
    if pat2_raw is None:
        return (s_ln, s_ln)

    pat2 = _unescape_quoted(pat2_raw)
    matches2 = [ln for ln in range(s_ln, search_end + 1) if pat2 in lines[ln - 1]]
    if len(matches2) != 1:
        raise AnchorError(
            f"End pattern '{pat2}' after line {s_ln} inside '{scope_clean or file_path.name}' "
            f"in '{file_path}' matched {len(matches2)} lines (expected exactly 1)"
        )
    return (s_ln, matches2[0])


def resolve_anchor(file_path: Path, spec: str) -> tuple[int, int]:
    """Resolve an anchor specification (`sym`, `a..b`, or `Scope["p1".."p2"]`) to 1-indexed lines."""
    clean_spec = spec.strip()
    if not clean_spec:
        raise AnchorError(f"Empty anchor specification for '{file_path}'")

    symbols = extract_symbols(file_path)
    if "[" in clean_spec:
        m = _SPAN_SPEC_RE.match(clean_spec)
        if not m or m.group("p1") is None:
            raise AnchorError(f"Malformed statement-slice anchor '{clean_spec}' for '{file_path}'")
        lines = file_path.read_text(encoding="utf-8").splitlines()
        return _resolve_bracketed_slice(
            file_path,
            lines,
            symbols,
            m.group("scope") or "",
            m.group("p1"),
            m.group("p2"),
        )

    if ".." in clean_spec:
        parts = clean_spec.split("..")
        if len(parts) != 2 or not parts[0].strip() or not parts[1].strip():
            raise AnchorError(f"Malformed symbol-span anchor '{clean_spec}' for '{file_path}'")
        s1, _ = _resolve_symbol_name(symbols, parts[0], file_path)
        _, e2 = _resolve_symbol_name(symbols, parts[1], file_path)
        if s1 > e2:
            raise AnchorError(
                f"Reversed symbol span '{clean_spec}' in '{file_path}' ({s1} > {e2})"
            )
        return (s1, e2)

    return _resolve_symbol_name(symbols, clean_spec, file_path)
