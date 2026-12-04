"""Unit tests for `scripts/code_anchors.py` and `scripts/lib/anchors/`.

Purpose:
  Verify Python AST extraction, SystemVerilog module/function/param/block parsing,
  C macro/header/function parsing, Assembly label extraction, Bash functions,
  bracketed statement slices, and fail-fast `AnchorError` diagnostics.

Usage:
  uv run --with-requirements requirements-dev.txt pytest -v scripts/tests/test_code_anchors.py

Invariants:
  - Runs strictly inside `tmp_path` without mutating repository source files.
  - Uses zero cross-module `_private` accesses.
"""

from __future__ import annotations

from pathlib import Path

import code_anchors
import pytest
from lib.anchors import AnchorError, extract_symbols, resolve_anchor

from tests.conftest import write_text


def test_code_anchors_python_symbols_and_slices(tmp_path: Path) -> None:
    """Verify Python AST extraction, unique vs. ambiguous methods, constants, and bracket slices."""
    py_file = write_text(
        tmp_path / "mod.py",
        "CONST_A = 1\n"
        "CONST_B: int = 2\n"
        "\n"
        "@staticmethod\n"
        "def helper(x: int) -> int:\n"
        "    y = x + 1\n"
        "    return y\n"
        "\n"
        "class Alpha:\n"
        "    def unique_m(self) -> int:\n"
        "        return 10\n"
        "    def shared(self) -> int:\n"
        "        return 20\n"
        "\n"
        "class Beta:\n"
        "    def shared(self) -> int:\n"
        "        return 30\n",
    )
    syms = extract_symbols(py_file)
    assert syms["CONST_A"] == (1, 1)
    assert syms["CONST_B"] == (2, 2)
    assert resolve_anchor(py_file, "helper()") == (4, 7)
    assert resolve_anchor(py_file, "unique_m") == (10, 11)
    assert resolve_anchor(py_file, "Beta.shared") == (16, 17)
    assert "shared" not in syms  # Ambiguous across Alpha and Beta
    assert code_anchors.resolve_anchor(py_file, "CONST_A..helper") == (1, 7)
    assert resolve_anchor(py_file, "Alpha.shared['return 20']") == (13, 13)
    assert resolve_anchor(py_file, '["y = x + 1".."return y"]') == (6, 7)


def test_code_anchors_sv_c_asm_shell_and_errors(tmp_path: Path) -> None:
    """Verify SystemVerilog, C/Assembly, and Shell parsers plus AnchorError diagnostics."""
    sv = write_text(
        tmp_path / "core.sv",
        "module core;\n"
        "  localparam WIDTH = 32;\n"
        "  function automatic int add1(int x);\n"
        "    return x + 1;\n"
        "  endfunction\n"
        "  always_comb begin : decode_blk\n"
        "    int z = 0;\n"
        "  end\n"
        "endmodule\n",
    )
    c_src = write_text(
        tmp_path / "boot.c",
        "#define SUM(a, b) \\\n  ((a) + (b))\n"
        "int main(void) {\n"
        "  if (1) { return 0; }\n"
        "}\n",
    )
    asm_src = write_text(tmp_path / "start.S", "reset_vec:\n  nop\nhalt:\n  j halt\n")
    sh_src = write_text(
        tmp_path / "run.sh",
        "FOO=bar\n"
        "helper() {\n"
        '  if [ -n "$FOO" ]; then echo "{ok}"; fi\n'
        "}\n",
    )
    txt = write_text(tmp_path / "notes.txt", "FOO=bar\ndef ignored() -> int:\n    return 1\n")

    assert resolve_anchor(sv, "core") == (1, 9)
    assert resolve_anchor(sv, "WIDTH") == (2, 2)
    assert resolve_anchor(sv, "add1") == (3, 5)
    assert resolve_anchor(sv, "decode_blk") == (6, 8)
    assert resolve_anchor(c_src, "SUM") == (1, 2)
    assert resolve_anchor(c_src, "main") == (3, 5)
    assert resolve_anchor(asm_src, "reset_vec") == (1, 2)
    assert resolve_anchor(asm_src, "halt") == (3, 4)
    assert resolve_anchor(sh_src, "FOO") == (1, 1)
    assert resolve_anchor(sh_src, "helper") == (2, 4)
    assert extract_symbols(txt) == {}

    bad_anchors = (
        (sv, "", "Empty anchor specification"),
        (sv, "missing", "Symbol 'missing' not found"),
        (sv, "a..b..c", "Malformed symbol-span anchor"),
        (sv, "add1..WIDTH", "Reversed symbol span"),
        (sv, "core[unquoted]", "Malformed statement-slice anchor"),
        (sv, '["nope"]', "Pattern 'nope'.*matched 0 lines"),
        (c_src, '["return 0".."nope"]', "End pattern 'nope'.*matched 0 lines"),
    )
    for target, bad, err_pattern in bad_anchors:
        with pytest.raises(AnchorError, match=err_pattern):
            resolve_anchor(target, bad)


def test_code_anchors_parser_edge_cases(tmp_path: Path) -> None:
    """Cover unclosed C braces, shell ${#var}, SV block comments, EOF macros, and multiline C headers."""
    unclosed_c = write_text(tmp_path / "unclosed.c", "int f(void) {\n  return 1;\n")
    with pytest.raises(AnchorError, match="Unclosed"):
        extract_symbols(unclosed_c)
    sh_len = write_text(tmp_path / "len.sh", "fn() {\n  echo ${#HOME}\n}\n")
    assert resolve_anchor(sh_len, "fn") == (1, 3)
    sv_cmt = write_text(
        tmp_path / "sv_cmt.sv",
        "module m;\n  always_comb begin : blk\n    // end fake\n    /* begin fake */\n  end\nendmodule\n",
    )
    assert resolve_anchor(sv_cmt, "blk") == (2, 5)
    eof_macro = write_text(tmp_path / "eof.h", "#define M(x) \\")
    assert resolve_anchor(eof_macro, "M") == (1, 1)
    multiline_c = write_text(
        tmp_path / "isr.c",
        "static inline int\nhandle_irq(int a,\n           int b) {\n  return a + b;\n}\n",
    )
    assert resolve_anchor(multiline_c, "handle_irq") == (1, 5)
