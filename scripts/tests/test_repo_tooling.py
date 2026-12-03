#!/usr/bin/env python3
"""Unit tests for Apex code-sync, textbook-gate, and artifact quality tooling.

Purpose:
  Verify every parser branch, sync rewrite rule, git prose-impact detector,
  book hygiene validator, and AST/Shell/RTL/Ruff quality gate across:
    - `scripts/code_anchors.py`
    - `scripts/sync_book.py`
    - `scripts/check_book.py`
    - `scripts/check_code.py`

Usage:
  uv run --with-requirements requirements-dev.txt pytest -v \\
    --cov=code_anchors --cov=sync_book --cov=check_book --cov=check_code \\
    --cov-fail-under=95 scripts/tests/test_repo_tooling.py

Invariants:
  - Runs strictly in `tmp_path` without mutating repository chapters or scripts.
  - Maintains >=95% line coverage across all code-sync and quality-gate tooling.
"""

from __future__ import annotations

import shutil
from collections.abc import Callable
from pathlib import Path

import check_book
import check_code
import code_anchors
import pytest
import sync_book

from tests.conftest import FakeProc, init_git_repo, write_text

# Independent line-count constants derived from the documented 80-line spec cap (decoupled from check_code.MAX_FUNC_LINES).
SPEC_MAX_FUNC_LINES = 80
DOC_FUNC_OVERHEAD_LINES = 3  # def + docstring + return
EXACT_LIMIT_BODY_LINES = SPEC_MAX_FUNC_LINES - DOC_FUNC_OVERHEAD_LINES
ONE_OVER_LIMIT_BODY_LINES = EXACT_LIMIT_BODY_LINES + 1
OVER_LIMIT_BODY_LINES = SPEC_MAX_FUNC_LINES + 2
SV_BLOCK_OVERHEAD_LINES = 2  # always_comb begin + end
EXACT_LIMIT_SV_BODY_LINES = SPEC_MAX_FUNC_LINES - SV_BLOCK_OVERHEAD_LINES
# Individual blocks stay <= 80 lines (45 + 2 = 47 <= 80), while erroneously merging two branches exceeds 80 (90 > 80).
HALF_OVER_LIMIT_BODY_LINES = 45


def _make_runner(returncode: int = 0, stdout: str = "", stderr: str = "") -> tuple[list[list[str]], Callable[..., FakeProc]]:
    """Return `(recorded_cmds, fake_subprocess_run)` capturing invoked CLI commands with preset exit/output."""
    seen_cmds: list[list[str]] = []

    def _run(cmd: list[str], **_kw: object) -> FakeProc:
        """Record `cmd` and return the configured `FakeProc`."""
        seen_cmds.append(cmd)
        return FakeProc(cmd, returncode, stdout, stderr)

    return seen_cmds, _run


def _verilator_y_dirs(cmds: list[list[str]]) -> list[str]:
    """Extract directory arguments paired immediately after `-y` flags from captured Verilator commands."""
    return [c[i + 1] for c in cmds for i, tok in enumerate(c[:-1]) if tok == "-y"]


def _make_git_book_repo(tmp_path: Path) -> tuple[Path, Path]:
    """Create an initialized git repo with one Python module and one intentionally drifted chapter."""
    src = write_text(
        tmp_path / "systems" / "demo" / "sim" / "alu.py",
        '"""ALU module."""\n'
        "\n"
        "MASK = 0xFF\n"
        "\n"
        "def add(a: int, b: int) -> int:\n"
        '    """Add two ints."""\n'
        "    return (a + b) & MASK\n",
    )
    chap = write_text(
        tmp_path / "systems" / "demo" / "chapters" / "01_alu.md",
        "# Chapter 1\n\n"
        "## Section One Adder\n\n"
        "See [`add`](../sim/alu.py#L1) in [`alu.py`](../sim/alu.py) (`1` lines).\n\n"
        "<!-- book-sync: add -->\n"
        "<<< @/systems/demo/sim/alu.py#L1\n",
    )
    init_git_repo(tmp_path, commit_message="initial")
    return src, chap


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
    syms = code_anchors.extract_symbols(py_file)
    assert syms["CONST_A"] == (1, 1)
    assert syms["CONST_B"] == (2, 2)
    assert code_anchors.resolve_anchor(py_file, "helper()") == (4, 7)
    assert code_anchors.resolve_anchor(py_file, "unique_m") == (10, 11)
    assert code_anchors.resolve_anchor(py_file, "Beta.shared") == (16, 17)
    assert "shared" not in syms  # Ambiguous across Alpha and Beta
    assert code_anchors.resolve_anchor(py_file, "CONST_A..helper") == (1, 7)
    assert code_anchors.resolve_anchor(py_file, "Alpha.shared['return 20']") == (13, 13)
    assert code_anchors.resolve_anchor(py_file, '["y = x + 1".."return y"]') == (6, 7)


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

    assert code_anchors.resolve_anchor(sv, "core") == (1, 9)
    assert code_anchors.resolve_anchor(sv, "WIDTH") == (2, 2)
    assert code_anchors.resolve_anchor(sv, "add1") == (3, 5)
    assert code_anchors.resolve_anchor(sv, "decode_blk") == (6, 8)
    assert code_anchors.resolve_anchor(c_src, "SUM") == (1, 2)
    assert code_anchors.resolve_anchor(c_src, "main") == (3, 5)
    assert code_anchors.resolve_anchor(asm_src, "reset_vec") == (1, 2)
    assert code_anchors.resolve_anchor(asm_src, "halt") == (3, 4)
    assert code_anchors.resolve_anchor(sh_src, "FOO") == (1, 1)
    assert code_anchors.resolve_anchor(sh_src, "helper") == (2, 4)
    assert code_anchors.extract_symbols(txt) == {}

    # Each negative case pairs a target file with an anchor spec and its expected failure reason.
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
        with pytest.raises(code_anchors.AnchorError, match=err_pattern):
            code_anchors.resolve_anchor(target, bad)


def test_sync_book_rewrites_and_fences(tmp_path: Path) -> None:
    """Verify sync_book rewrites transclusions, links, labels, and badges while ignoring fences."""
    write_text(
        tmp_path / "systems" / "demo" / "sim" / "alu.py",
        "PAD = 0\n"
        "PAD2 = 1\n"
        "def compute(x: int) -> int:\n"
        "    val = x * 2\n"
        "    return val + 1\n",
    )
    chap = write_text(
        tmp_path / "systems" / "demo" / "chapters" / "01.md",
        "# Ch 1\n\n"
        "Call [`compute(x)`](../sim/alu.py#L1), [`compute`](../sim/alu.py), or [body lines 1–1](../sim/alu.py#L1 \"anchor: compute['val = x * 2'..'return val + 1']\").\n"
        'File [`alu.py`](../sim/alu.py) (`1` lines), [`unknown_sym`](../sim/alu.py), [external](https://example.com#L1), inline `[body](../sim/alu.py#L1 "anchor: compute")`, [miss](nope.py#L1).\n\n'
        "<!-- book-sync: compute -->\n"
        "<<< @/systems/demo/sim/alu.py#L1\n\n"
        "```md\n"
        "<!-- book-sync: fake -->\n"
        "<<< @/systems/demo/sim/alu.py#L1\n"
        "```\n"
        "$$\n"
        "[`compute`](../sim/alu.py#L1)\n"
        "$$\n",
    )
    original = chap.read_text(encoding="utf-8")
    changed, errors = sync_book.sync_all_chapters(tmp_path, check_only=True)
    assert errors == []
    assert changed == [chap]
    assert chap.read_text(encoding="utf-8") == original

    changed2, errors2 = sync_book.sync_all_chapters(tmp_path, check_only=False)
    assert errors2 == []
    assert changed2 == [chap]
    updated = chap.read_text(encoding="utf-8")
    assert "[`compute(x)`](../sim/alu.py#L3-L5)" in updated
    assert "[`compute`](../sim/alu.py#L3-L5)" in updated
    assert '[body lines 4–5](../sim/alu.py#L4-L5 "anchor: compute[\'val = x * 2\'..\'return val + 1\']")' in updated
    assert "(`5` lines)" in updated
    assert "<<< @/systems/demo/sim/alu.py#L3-L5" in updated
    # External/inline/unknown links, fenced directives, and display math blocks must stay unmodified.
    for untouched in (
        "[`unknown_sym`](../sim/alu.py)",
        "[external](https://example.com#L1)",
        '`[body](../sim/alu.py#L1 "anchor: compute")`',
        "[miss](nope.py#L1)",
        "<!-- book-sync: fake -->\n<<< @/systems/demo/sim/alu.py#L1",
        "$$\n[`compute`](../sim/alu.py#L1)\n$$",
    ):
        assert untouched in updated

    chap.write_text(chap.read_text(encoding="utf-8") + '\n[bad](../sim/alu.py "anchor: no_such_sym")\n', encoding="utf-8")
    _, bad_anchor_errs = sync_book.sync_all_chapters(tmp_path, check_only=True)
    assert len(bad_anchor_errs) == 1
    assert "no_such_sym" in bad_anchor_errs[0]


def test_sync_book_prose_impact_and_cli(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify git diff prose-impact distinguishes line shifts from edits inside transcluded spans."""
    src, chap = _make_git_book_repo(tmp_path)
    # Edit above `add`: shifts line numbers only, should report zero prose impact on `add`
    src.write_text(
        '"""ALU module."""\n'
        "\n"
        "HEADER_COMMENT = 1\n"
        "MASK = 0xFF\n\n"
        "def add(a: int, b: int) -> int:\n"
        '    """Add two ints."""\n'
        "    return (a + b) & MASK\n",
        encoding="utf-8",
    )
    assert sync_book.detect_prose_impact("HEAD", tmp_path) == []

    # Edit inside `add`: triggers prose impact warning pointing at Section One
    src.write_text(
        src.read_text(encoding="utf-8").replace("return (a + b) & MASK", "return (a + b + 0) & MASK"),
        encoding="utf-8",
    )
    impacts = sync_book.detect_prose_impact("HEAD", tmp_path)
    assert len(impacts) == 1
    assert "Section One Adder" in impacts[0]
    assert "(add)" in impacts[0]

    monkeypatch.setattr(sync_book, "ROOT_DIR", tmp_path)
    assert sync_book.main(["--check"]) == 1  # Drift before sync
    assert sync_book.main([]) == 0           # Auto-sync fixes drift
    assert sync_book.main(["--check"]) == 0  # Clean now
    capsys.readouterr()
    assert sync_book.main(["--prose-impact", "HEAD"]) == 0
    captured = capsys.readouterr().out
    assert "Section One Adder" in captured
    assert "(add)" in captured
    with pytest.raises(RuntimeError, match="nonexistent_ref_xyz"):
        sync_book.detect_prose_impact("nonexistent_ref_xyz", tmp_path)

    chap.write_text(chap.read_text(encoding="utf-8").replace("book-sync: add", "book-sync: missing_fn"), encoding="utf-8")
    assert sync_book.main(["--check"]) == 1


def test_check_book_detects_all_violations(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify check_book catches legacy directives, unanchored links, bare lines, tildes, and open math."""
    write_text(tmp_path / "systems" / "demo" / "sim" / "a.py", "def f() -> int:\n    return 1\n")
    chap = write_text(
        tmp_path / "systems" / "demo" / "chapters" / "01.md",
        "<!-- expect-symbol: f -->\n"
        "<!-- book-sync: f -->\n"
        "no transclude here\n"
        "<<< @/systems/demo/sim/a.py#L1-L99\n"
        "<<< @/systems/demo/sim/missing.py#L1\n"
        "<<< @/systems/demo/sim/a.py#L1-L2\n"
        "[bad](../sim/missing.py#L1) [oob](../sim/a.py#L9) [unanchored](../sim/a.py#L1) [drift](../sim/a.py#L1 \"anchor: f\")\n"
        "Roughly ~5 ms~ strike, see line 42.\n"
        "$$\nx = 1\n",
    )
    result = check_book.validate_chapters(tmp_path)
    assert result.chapter_count == 1
    joined = "\n".join(result.errors)
    for expected_msg in (
        "Legacy '<!-- expect-symbol:",
        "Unused book-sync directive",
        "Out-of-bounds transclusion",
        "Transcluded file does not exist",
        "Missing '<!-- book-sync:",
        "Broken relative link target",
        "Out-of-bounds line citation",
        "Unanchored #L link",
        "Line link drift",
        "GFM strikethrough",
        "Unanchored prose line number",
        "Unclosed '$$' math block",
    ):
        assert expected_msg in joined

    monkeypatch.setattr(check_book, "ROOT_DIR", tmp_path)
    assert check_book.main() == 1

    # Now replace with clean synced chapter and verify exit 0
    chap.write_text(
        "# Clean\n\nSee [`f`](../sim/a.py#L1-L2) in [`a.py`](../sim/a.py) (`2` lines).\n\n"
        "<!-- book-sync: f -->\n"
        "<<< @/systems/demo/sim/a.py#L1-L2\n",
        encoding="utf-8",
    )
    assert check_book.main() == 0


def test_check_code_python_and_shell_gates(tmp_path: Path) -> None:
    """Verify check_code flags missing docstrings, 80/81L Python boundaries, unexplained pragmas, and shell defects."""
    assert check_code.MAX_FUNC_LINES == SPEC_MAX_FUNC_LINES
    long_body = "\n".join("    x += 1" for _ in range(OVER_LIMIT_BODY_LINES))
    bad_py = write_text(
        tmp_path / "scripts" / "bad.py",
        "import os  # noqa: F401\n"
        "def nodoc(x: int) -> int:\n"
        f"{long_body}\n"
        "    return x\n",
    )
    # Exact 80-line passing vs 81-line failing boundary (`DOC_FUNC_OVERHEAD_LINES` + body).
    boundary_py = write_text(
        tmp_path / "scripts" / "boundary.py",
        '"""Boundary module."""\n\n'
        "def exact_80(x: int) -> int:\n"
        '    """Pass at 80 lines."""\n'
        + "\n".join("    x += 1" for _ in range(EXACT_LIMIT_BODY_LINES))
        + "\n    return x\n\n"
        "def exact_81(x: int) -> int:\n"
        '    """Fail at 81 lines."""\n'
        + "\n".join("    x += 1" for _ in range(ONE_OVER_LIMIT_BODY_LINES))
        + "\n    return x\n",
    )
    exempt_py = write_text(
        tmp_path / "scripts" / "exempt.py",
        '"""Exempt module."""\n\n'
        "# code-gate: allow-long-dispatch (test exemption)\n"
        "def ok_long() -> int:\n"
        '    """Exempted dispatcher."""\n'
        "    x = 0\n"
        f"{long_body}\n"
        "    return x\n",
    )
    bad_sh = write_text(
        tmp_path / "scripts" / "bad.sh",
        "#!/usr/bin/env bash\n"
        "#\n"
        "# shellcheck disable=SC2034\n"
        "function helper {\n"
        "  source scripts/env.sh\n"
        '  msg="$(echo "Error; source missing")"\n'
        '  echo "Error; source directory missing # shellcheck disable=SC1091" \'ok; source x\' \\#notcomment\n'
        "  grep -rn else . >/dev/null\n"
        "  echo ok # source ./ignored_comment.sh\n"
        "  if [ $foo ; then echo hi\n"
        "}\n",
    )

    py_errs = "\n".join(check_code.check_python_file(bad_py, tmp_path))
    expected_lines = OVER_LIMIT_BODY_LINES + 2  # def + body + return
    assert "Missing module docstring" in py_errs
    assert "Missing docstring on function 'nodoc'" in py_errs
    assert f"Function 'nodoc' is {expected_lines} lines (limit {SPEC_MAX_FUNC_LINES}" in py_errs
    assert "Unexplained '# noqa'" in py_errs
    assert check_code.check_python_file(exempt_py, tmp_path) == []

    boundary_errs = check_code.check_python_file(boundary_py, tmp_path)
    assert len(boundary_errs) == 1
    assert f"Function 'exact_81' is {SPEC_MAX_FUNC_LINES + 1} lines (limit {SPEC_MAX_FUNC_LINES}" in boundary_errs[0]

    sh_errs = "\n".join(check_code.check_shell_file(bad_sh, tmp_path))
    assert "Missing 'set -euo pipefail'" in sh_errs
    assert "Missing top contract header" in sh_errs
    assert "Missing doc comment immediately above shell function 'helper'" in sh_errs
    assert sh_errs.count("Unexplained '# shellcheck'") == 1
    assert sh_errs.count("CWD-fragile") == 1
    assert "bash -n failed" in sh_errs


def test_check_code_rtl_and_clean_workspace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify check_code flags SystemVerilog defects and passes clean shell + __pycache__ workspaces."""
    bad_sv = write_text(
        tmp_path / "systems" / "demo" / "rtl" / "bad.sv",
        "// verilator lint_off WIDTH\nmodule m; endmodule\n",
    )
    sv_errs = "\n".join(check_code.check_rtl_or_c_file(bad_sv, tmp_path))
    assert "Missing top contract header" in sv_errs
    assert "Unexplained 'verilator lint_off'" in sv_errs

    monkeypatch.setattr(check_code, "_run_ruff", lambda _py, _root: [])
    monkeypatch.setattr(check_code, "ROOT_DIR", tmp_path)
    assert check_code.main([]) == 1

    shutil.rmtree(tmp_path / "systems")
    write_text(tmp_path / "scripts" / "__pycache__" / "ignored.py", "def bad(): pass\n")
    write_text(
        tmp_path / "scripts" / "good.sh",
        "#!/usr/bin/env bash\n"
        "# Purpose: Clean helper.\n"
        "# Usage: bash good.sh\n"
        "set -euo pipefail\n"
        "# Print status banner.\n"
        "say_ok() {\n"
        '  echo "ok"\n'
        "}\n",
    )
    assert check_code.main([]) == 0


def test_check_code_syntax_errors_and_tool_wrappers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify check_code syntax diagnostics, explicit file collection, and failing Ruff/Verilator wrappers."""
    syn_err = write_text(tmp_path / "scripts" / "broken.py", "def oops(:\n")
    assert "Python syntax error" in "\n".join(check_code.check_python_file(syn_err, tmp_path))
    assert check_code.collect_target_files(tmp_path, [str(syn_err)]) == ([syn_err.resolve()], [])

    seen_cmds, fail_run = _make_runner(returncode=1, stdout="tool-err")
    with monkeypatch.context() as mp:
        mp.setattr(check_code.subprocess, "run", fail_run)
        mp.setattr(check_code.shutil, "which", lambda name: f"/bin/{name}" if name in {"ruff", "verilator"} else None)
        ruff_errs = "\n".join(check_code._run_ruff([syn_err], tmp_path))
        assert "ruff check failed" in ruff_errs
        assert "tool-err" in ruff_errs
        assert seen_cmds[-1][:2] == ["/bin/ruff", "check"]
        sv = write_text(tmp_path / "systems" / "demo" / "rtl" / "c.sv", "// Purpose: demo\nmodule c; endmodule\n")
        ver_errs = "\n".join(check_code.check_rtl_or_c_file(sv, tmp_path))
        assert "verilator --lint-only failed" in ver_errs
        assert "tool-err" in ver_errs
        assert "--lint-only" in seen_cmds[-1]
        # When `ruff` is absent from PATH, `_run_ruff` falls back to `uv run --with ruff ruff check`.
        mp.setattr(check_code.shutil, "which", lambda name: "/bin/uv" if name == "uv" else None)
        uv_errs = "\n".join(check_code._run_ruff([syn_err], tmp_path))
        assert "ruff check failed" in uv_errs
        assert seen_cmds[-1][:5] == ["/bin/uv", "run", "--with", "ruff", "ruff"]


def test_check_book_fences_links_and_drift(tmp_path: Path) -> None:
    """Verify check_book ignores fences/inline code/fragments while flagging drift and bad anchors."""
    write_text(tmp_path / "systems" / "demo" / "sim" / "a.py", "CONST = 1\ndef f() -> int:\n    return 1\n")
    write_text(
        tmp_path / "systems" / "demo" / "chapters" / "01.md",
        "# T\n\n"
        "```python\n<<< @/systems/demo/sim/a.py#L1\n```\n"
        "`[f](a.py#L1)` [ext](https://x.test) [sec](#top) [frag](../sim/a.py#hdr) [`a + b`](../sim/a.py#L1)\n"
        "[miss](../sim/a.py#L1 \"anchor: nope\")\n"
        "<!-- book-sync: f -->\n<<< @/systems/demo/sim/a.py#L1\n"
        "<!-- book-sync: missing_sym -->\n<<< @/systems/demo/sim/a.py#L1\n",
    )
    errs = check_book.validate_chapters(tmp_path).errors
    joined = "\n".join(errs)
    # Exact count (4) proves the 5 ignored fence/inline/URL/fragment constructs produced zero false positives,
    # while the non-symbol expression link `[`a + b`](../sim/a.py#L1)` is flagged as unanchored.
    assert len(errs) == 4
    assert "Unanchored #L link '../sim/a.py#L1'" in joined
    assert "Transclusion drift for 'f'" in joined
    assert "Symbol 'missing_sym' not found" in joined
    assert "Symbol 'nope' not found" in joined


def test_sync_book_labels_and_clean_prose_impact(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify single-line label rewrites, missing-anchor errors, and prose-impact missing-anchor skips."""
    write_text(tmp_path / "systems" / "demo" / "sim" / "a.py", "CONST = 1\ndef f() -> int:\n    return 1\n")
    chap = write_text(
        tmp_path / "systems" / "demo" / "chapters" / "01.md",
        '## Sec\n\nSee [line 99](../sim/a.py#L99 "anchor: CONST") and [`a + b`](../sim/a.py#L1) [#sec](#sec).\n\n'
        "<!-- book-sync: missing_sym -->\n<<< @/systems/demo/sim/a.py#L1\n",
    )
    updated, sync_errs = sync_book.sync_chapter_text(chap, tmp_path)
    assert '[line 1](../sim/a.py#L1 "anchor: CONST")' in updated
    assert "[`a + b`](../sim/a.py#L1) [#sec](#sec)" in updated
    assert len(sync_errs) == 1
    assert "missing_sym" in sync_errs[0]

    src2, chap2 = _make_git_book_repo(tmp_path / "repo2")
    monkeypatch.setattr(sync_book, "ROOT_DIR", tmp_path / "repo2")
    assert sync_book.main(["--prose-impact", "HEAD"]) == 0
    # Unresolvable `book-sync` anchors are skipped cleanly by `detect_prose_impact` instead of crashing.
    src2.write_text("MASK = 1\n", encoding="utf-8")
    chap2.write_text(chap2.read_text(encoding="utf-8").replace("book-sync: add", "book-sync: nope"), encoding="utf-8")
    assert sync_book.detect_prose_impact("HEAD", tmp_path / "repo2") == []


def test_code_anchors_parser_edge_cases(tmp_path: Path) -> None:
    """Cover unclosed C braces, shell ${#var}, SV block comments, EOF macros, and multiline C headers."""
    unclosed_c = write_text(tmp_path / "unclosed.c", "int f(void) {\n  return 1;\n")
    with pytest.raises(code_anchors.AnchorError, match="Unclosed"):
        code_anchors.extract_symbols(unclosed_c)
    sh_len = write_text(tmp_path / "len.sh", "fn() {\n  echo ${#HOME}\n}\n")
    assert code_anchors.resolve_anchor(sh_len, "fn") == (1, 3)
    sv_cmt = write_text(
        tmp_path / "sv_cmt.sv",
        "module m;\n  always_comb begin : blk\n    // end fake\n    /* begin fake */\n  end\nendmodule\n",
    )
    assert code_anchors.resolve_anchor(sv_cmt, "blk") == (2, 5)
    eof_macro = write_text(tmp_path / "eof.h", "#define M(x) \\")
    assert code_anchors.resolve_anchor(eof_macro, "M") == (1, 1)
    multiline_c = write_text(tmp_path / "isr.c", "static inline int\nhandle_irq(int a,\n           int b) {\n  return a + b;\n}\n")
    assert code_anchors.resolve_anchor(multiline_c, "handle_irq") == (1, 5)


def test_sync_book_binary_escapes_and_4tick_fences(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Cover binary links, path escapes, 4-backtick fences, missing transclusions, and bad git refs."""
    repo = tmp_path / "repo"
    (repo / "systems" / "demo" / "sim").mkdir(parents=True, exist_ok=True)
    (repo / "systems" / "demo" / "sim" / "blob.bin").write_bytes(b"\x80\xff\x00\xfe")
    write_text(repo / "systems" / "demo" / "sim" / "alu.py", "PAD = 0\ndef f() -> int:\n    return 1\n")
    write_text(tmp_path / "outside.py", "X = 1\n")
    # Escaped backtick outside code still lets `[f]` sync to #L2-L3; multi-backtick code span and 4-tick fence
    # hide intentionally invalid targets so any broken parser would emit extra errors.
    chap = write_text(
        repo / "systems" / "demo" / "chapters" / "01.md",
        "# H\n\n"
        "[bin](../sim/blob.bin) [esc](../../../../outside.py#L1) "
        "\\` [`f`](../sim/alu.py#L1) `` `[skip](../../../../outside.py#L1)` ``\n"
        "````md\n```python\n<!-- book-sync: f -->\n<<< @/systems/demo/sim/missing.py#L99\n```\nnot_closing ``` still_in_fence\n````\n"
        "<!-- book-sync: f -->\n<<< @/systems/demo/sim/missing.py#L1\n"
        "<!-- book-sync: f -->\n<<< @/../../outside.py#L1\n",
    )
    synced, errs = sync_book.sync_chapter_text(chap, repo)
    assert len(errs) == 3
    joined = "\n".join(errs)
    assert "Path escapes repository root" in joined
    assert "Transcluded file does not exist" in joined
    assert "Transclusion escapes repository root" in joined
    assert "[bin](../sim/blob.bin)" in synced
    assert "\\` [`f`](../sim/alu.py#L2-L3) `` `[skip](../../../../outside.py#L1)` ``" in synced
    assert "```python\n<!-- book-sync: f -->\n<<< @/systems/demo/sim/missing.py#L99" in synced

    _make_git_book_repo(tmp_path / "g")
    monkeypatch.setattr(sync_book, "ROOT_DIR", tmp_path / "g")
    assert sync_book.main(["--prose-impact", "nonexistent_ref_999"]) == 1


def test_check_book_unclosed_fences_and_escapes(tmp_path: Path) -> None:
    """Cover check_book unclosed fences, escaped currency '$', inline-code tildes, strikethrough, and repo escapes."""
    write_text(
        tmp_path / "systems" / "demo" / "chapters" / "01.md",
        "# H\n\nCost \\$10 and ~5 ms~ (`~tilde~`). [esc](../../../../outside.py#L1)\n"
        "<<< @/../../outside.py#L1\n"
        "````md\n<!-- still open fence\n",
    )
    errs = check_book.validate_chapters(tmp_path).errors
    joined = "\n".join(errs)
    assert len(errs) == 4
    assert "Unclosed fenced code block" in joined
    assert joined.count("GFM strikethrough") == 1
    assert joined.count("escapes repository root") == 2


def test_check_code_paths_pragmas_and_missing_linters(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Cover unsupported extensions, shell strict-mode/pragmas/CWD checks, ruff: noqa, and missing linters."""
    md_file = write_text(tmp_path / "systems" / "demo" / "chapters" / "01.md", "# Chapter\n")
    paths, path_errs = check_code.collect_target_files(tmp_path, [str(tmp_path / "nope.py"), str(md_file)])
    assert paths == []
    assert len(path_errs) == 2
    assert "does not exist" in path_errs[0]
    assert "Unsupported file extension '.md'" in path_errs[1]

    dir_py = write_text(tmp_path / "systems" / "demo" / "sim" / "ok.py", '"""Doc."""\n')
    write_text(tmp_path / "systems" / "demo" / "sim" / "__pycache__" / "skip.py", "x = 1\n")
    dir_paths, dir_errs = check_code.collect_target_files(tmp_path, [str(dir_py.parent), str(dir_py)])
    assert dir_paths == [dir_py.resolve()]
    assert dir_errs == []

    bad_sh = write_text(
        tmp_path / "scripts" / "dot.sh",
        "#!/usr/bin/env bash\n# Purpose: p\n# Usage: u\n# set -euo pipefail\n\n"
        "# shellcheck disable=SC2034 #\n"
        'if true; then source "./env.sh"; fi\n'
        "# Valid shared doc for stacked shellcheck directives\n"
        "# shellcheck source=/dev/null\n"
        "# shellcheck disable=SC1091\n"
        "ok_fn() {\n  return 0\n}\n"
        "# Separated by a blank line, so not attached to gapped_fn\n\n"
        "gapped_fn() {\n  return 0\n}\n",
    )
    bad_py = write_text(tmp_path / "scripts" / "rnoqa.py", '"""Doc."""\n# ruff: noqa: F401\nX = 1\n')
    assert "Unexplained '# noqa'" in "\n".join(check_code.check_python_file(bad_py, tmp_path))

    _, ok_run = _make_runner()
    with monkeypatch.context() as mp:
        mp.setattr(check_code.shutil, "which", lambda n: f"/bin/{n}" if n == "shellcheck" else None)
        mp.setattr(check_code.subprocess, "run", ok_run)
        sh_errs = check_code.check_shell_file(bad_sh, tmp_path)
    assert len(sh_errs) == 4
    sh_joined = "\n".join(sh_errs)
    assert "Missing 'set -euo pipefail'" in sh_joined
    assert "Unexplained '# shellcheck'" in sh_joined
    assert "CWD-fragile" in sh_joined
    assert "Missing doc comment immediately above shell function 'gapped_fn'" in sh_joined

    sv = write_text(tmp_path / "systems" / "demo" / "rtl" / "m.sv", "// Purpose: p\nmodule m; endmodule\n")
    with monkeypatch.context() as mp:
        mp.setattr(check_code.shutil, "which", lambda _name: None)
        assert "Missing required linter 'ruff'" in "\n".join(check_code._run_ruff([bad_py], tmp_path))
        assert "Missing required linter 'shellcheck'" in "\n".join(check_code.check_shell_file(bad_sh, tmp_path))
        assert "Missing required RTL linter 'verilator'" in "\n".join(check_code.check_rtl_or_c_file(sv, tmp_path))


def test_check_code_tuple_import_and_assert_gates(tmp_path: Path) -> None:
    """Verify check_code flags >2-item tuple returns, local imports, and compound pytest asserts."""
    bad_mod = write_text(
        tmp_path / "scripts" / "readability_bad.py",
        '"""Bad readability demo."""\nfrom collections.abc import Callable\nfrom typing import Literal\n\n'
        "def bad_ret() -> tuple[int, int, bool]:\n"
        '    """Return opaque 3-tuple."""\n'
        "    import json\n"
        "    return 1, len(json.dumps({})), True\n\n"
        'def bad_str_ret() -> "tuple[int, int, int]":\n'
        '    """Return stringified 3-tuple."""\n'
        "    return 1, 2, 3\n\n"
        "def bad_untyped_ret():\n"
        '    """Return unannotated 3-tuple."""\n'
        "    return 1, 2, 3\n\n"
        'def ok_cb() -> Callable[[tuple[int, int, int]], Literal["tuple[int, int, int]"]]:\n'
        '    """Callback parameter tuple and Literal string must not false-positive."""\n'
        '    return lambda _t: "tuple[int, int, int]"\n\n'
        'def ok_bad_str() -> "not valid python [":\n'
        '    """Unparseable forward-ref string is ignored cleanly."""\n'
        "    return 1\n\n"
        "def ok_variadic() -> tuple[str, ...]:\n"
        '    """Homogeneous variadic tuple annotation stays allowed."""\n'
        '    return ("a", "b", "c")\n\n'
        "# code-gate: allow-tuple-return (explicit test exemption)\n"
        "def ok_ret() -> typing.Tuple[int, int, int]:\n"
        '    """Exempted 3-tuple."""\n'
        "    # code-gate: allow-local-import (optional runtime dep)\n"
        "    import math\n"
        "    return 1, 2, int(math.pi)\n",
    )
    bad_test = write_text(
        tmp_path / "scripts" / "test_readability_bad.py",
        '"""Bad test assert demo."""\n\n'
        "def test_demo() -> None:\n"
        '    """Check compound vs exempt asserts."""\n'
        "    a, b = 1, 2\n"
        '    assert a == 1 and "# code-gate: allow-compound-assert (not a comment)" != ""\n'
        "    # code-gate: allow-compound-assert (explicit test exemption)\n"
        "    assert a < b and b > 0\n",
    )
    mod_errs = check_code.check_python_file(bad_mod, tmp_path)
    assert len(mod_errs) == 4
    mod_joined = "\n".join(mod_errs)
    assert mod_joined.count("returns a 3-item positional tuple") == 3
    assert "Local import inside function" in mod_joined
    assert "ok_cb" not in mod_joined
    assert "ok_ret" not in mod_joined
    assert "math" not in mod_joined

    test_errs = check_code.check_python_file(bad_test, tmp_path)
    assert len(test_errs) == 1
    assert ":6] Compound 'assert ... and ...'" in test_errs[0]
    assert ":8]" not in test_errs[0]


def test_check_code_mypy_and_tautology(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify tautological assert checks plus mypy uv-preferred stub parity and venv fallback."""
    taut_test = write_text(
        tmp_path / "scripts" / "test_taut.py",
        '"""Taut."""\n\ndef test_bad() -> None:\n    """Check."""\n    assert True\n    assert 1 == 1\n'
        "    # code-gate: allow-tautology (fixture)\n    assert True\n",
    )
    py_errs = "\n".join(check_code.check_python_file(taut_test, tmp_path))
    assert py_errs.count("Tautological constant assert") == 2

    seen_cmds, ok_run = _make_runner()
    with monkeypatch.context() as mp:
        mp.setattr(check_code.shutil, "which", lambda _n: None)
        assert "Missing required type-checker 'mypy'" in "\n".join(check_code._run_mypy([taut_test], tmp_path))

        # Even when a direct mypy binary exists, prefer uv so cocotb/PyYAML/pytest stubs match CI.
        mp.setattr(check_code.shutil, "which", lambda n: f"/bin/{n}" if n in {"mypy", "uv"} else None)
        mp.setattr(check_code.subprocess, "run", ok_run)
        assert check_code._run_mypy([taut_test], tmp_path) == []
        assert seen_cmds[-1][:2] == ["/bin/uv", "run"]
        assert "cocotb" in seen_cmds[-1]
        assert "types-PyYAML" in seen_cmds[-1]

        # When uv is absent, direct mypy binary attaches `.tools/.venv/bin/python` if present.
        venv_py = write_text(tmp_path / ".tools" / ".venv" / "bin" / "python", "")
        mp.setattr(check_code.shutil, "which", lambda n: "/bin/mypy" if n == "mypy" else None)
        assert check_code._run_mypy([taut_test], tmp_path) == []
        assert "--python-executable" in seen_cmds[-1]
        assert str(venv_py) in seen_cmds[-1]

        mp.setattr(check_code.subprocess, "run", lambda *a, **kw: FakeProc([], 1, "bad type", ""))
        assert "mypy type check failed" in "\n".join(check_code._run_mypy([taut_test], tmp_path))


def test_check_code_rtl_block_and_search_dir_gates(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify Verilator search bounds, ignored build dirs, and SV always/case/for/if-else block caps."""
    long_sv = "\n".join("      q <= q + 1;" for _ in range(OVER_LIMIT_BODY_LINES))
    rtl_sub = tmp_path / "systems" / "demo" / "rtl" / "sub"
    bad_sv = write_text(
        rtl_sub / "top.sv",
        f"// Purpose: top\nmodule top(input logic clk);\n  always_ff @(posedge clk) begin\n{long_sv}\n  end\nendmodule\n",
    )
    write_text(tmp_path / "systems" / "demo" / "rtl" / "sim_build" / "gen.sv", "// generated\n")
    write_text(tmp_path / "systems" / "demo" / "rtl" / "defs.svh", "// Purpose: defs\n`define W 32\n")
    seen_cmds, ok_run = _make_runner()

    with monkeypatch.context() as mp:
        mp.setattr(check_code.shutil, "which", lambda n: f"/bin/{n}" if n == "verilator" else None)
        mp.setattr(check_code.subprocess, "run", ok_run)
        sv_errs = "\n".join(check_code.check_rtl_or_c_file(bad_sv, tmp_path))
        assert "missing 'Ports:' or 'Clock Domain'" in sv_errs
        assert "SystemVerilog 'always_ff' block is" in sv_errs
        y_dirs = _verilator_y_dirs(seen_cmds)
        assert str(tmp_path / "systems" / "demo" / "rtl") in y_dirs
        assert not any("sim_build" in d for d in y_dirs)
        assert check_code.check_rtl_or_c_file(tmp_path / "systems" / "demo" / "rtl" / "defs.svh", tmp_path) == []

        tb_sv = write_text(
            tmp_path / "systems" / "demo" / "tb" / "wrap.sv",
            "// Purpose: tb wrap\n// Clock Domain: clk\n// Keep verilator lint_off UNUSEDSIGNAL scoped\n"
            "// verilator lint_off UNUSEDSIGNAL\nmodule wrap(input logic clk); endmodule\n",
        )
        seen_cmds.clear()
        assert check_code.check_rtl_or_c_file(tb_sv, tmp_path) == []
        assert str(rtl_sub) in _verilator_y_dirs(seen_cmds)

        case_sv = write_text(
            tmp_path / "systems" / "demo" / "rtl" / "case_long.sv",
            "// Purpose: case\n// Clock Domain: none\nmodule c(input logic [1:0] s, output logic y);\n"
            "  /* multi-line block comment\n     still inside comment\n     always_comb begin */\n"
            "  always_comb case (s)\n"
            + "\n".join("    2'd0: y = 1'b0;" for _ in range(OVER_LIMIT_BODY_LINES))
            + "\n  endcase\nendmodule\n",
        )
        case_errs = check_code.check_rtl_or_c_file(case_sv, tmp_path)
        assert len(case_errs) == 1
        assert "always_comb" in case_errs[0]

        # Cover inline comment between tokens, identifier containing `else`, trailing `else`, and `for (...)`.
        branch_sv = write_text(
            tmp_path / "systems" / "demo" / "rtl" / "branch_long.sv",
            "// Purpose: if-else & for without outer begin\n// Clock Domain: clk\nmodule b(input logic clk, rst, use_else_mode);\n"
            f"  always_ff @(posedge clk)\n    if (rst) begin\n      q <= 1'b0;\n    end/*c*/else if (use_else_mode)\n      q <= 1'b1;\n    else begin\n{long_sv}\n    end\n"
            f"  always_comb\n    for (int i = 0; i < 4; i++) begin\n{long_sv}\n    end\nendmodule\n",
        )
        branch_errs = check_code.check_rtl_or_c_file(branch_sv, tmp_path)
        assert len(branch_errs) == 2
        branch_joined = "\n".join(branch_errs)
        assert "SystemVerilog 'always_ff' block is" in branch_joined
        assert "SystemVerilog 'always_comb' block is" in branch_joined

        # Conditional-generate `else` after K&R `end else begin` must not merge two HALF_OVER_LIMIT_BODY_LINES blocks.
        mid_sv = "\n".join("      q <= q + 1;" for _ in range(HALF_OVER_LIMIT_BODY_LINES))
        gen_sv = write_text(
            tmp_path / "systems" / "demo" / "rtl" / "gen_ok.sv",
            "// Purpose: generate if-else\n// Clock Domain: clk\nmodule g(input logic clk, rst);\n"
            f"  if (1)\n    always_ff @(posedge clk)\n      if (rst) begin\n        q <= 1'b0;\n      end else begin\n{mid_sv}\n      end\n"
            f"  else\n    always_comb begin\n{mid_sv}\n    end\nendmodule\n",
        )
        assert check_code.check_rtl_or_c_file(gen_sv, tmp_path) == []

        ext_dir = tmp_path / "outside_root"
        ext_sv = write_text(ext_dir / "ext.sv", "// Purpose: ext\nmodule ext; endmodule\n")
        write_text(ext_dir / "nested" / "sub.sv", "// should not be globbed\n")
        assert check_code._rtl_search_dirs(ext_sv, tmp_path / "systems") == [ext_dir.resolve()]


def test_check_code_c_header_and_asm_gates(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify C header guards, `.h`/`.c` multiline function-length checks, `-Werror`, and ASM headers."""
    long_c = "\n".join("  x += 1;" for _ in range(OVER_LIMIT_BODY_LINES))
    # Commented `#pragma once` and mismatched `#ifndef`/`#define` must fail; long inline `.h` function must fail too.
    bad_h = write_text(
        tmp_path / "systems" / "demo" / "fw" / "bad.h",
        "// Purpose: hdr\n// Prefer #ifndef over #pragma once\n#ifndef FOO_H\n#define BAR_H\n"
        f"static inline int big_h(int x) {{\n{long_c}\n  return x;\n}}\n#endif\n",
    )
    h_errs = check_code.check_rtl_or_c_file(bad_h, tmp_path)
    assert len(h_errs) == 2
    assert "missing include guard" in h_errs[0]
    assert "C function 'big_h' is" in h_errs[1]

    c_file = write_text(
        tmp_path / "systems" / "demo" / "fw" / "isr.c",
        "// Purpose: ISR\n// code-gate: allow-target-compiler (RISC-V CSR intrinsics)\n"
        f"static inline int\nhandle_irq(int a,\n           int b) {{\n  int c = '{{';\n  int x = a + b + c;\n{long_c}\n  return x;\n}}\n",
    )
    unclosed_c = write_text(
        tmp_path / "systems" / "demo" / "fw" / "unclosed.c",
        "// Purpose: bad\n// code-gate: allow-target-compiler (test)\nint broken(void) {\n  return 1;\n",
    )
    # With no host C compiler on PATH, valid `allow-target-compiler` must skip compiler lookup hermetically.
    with monkeypatch.context() as mp:
        mp.setattr(check_code.shutil, "which", lambda _n: None)
        c_errs = check_code.check_rtl_or_c_file(c_file, tmp_path)
        assert len(c_errs) == 1
        assert "C function 'handle_irq' is" in c_errs[0]
        unclosed_errs = check_code.check_rtl_or_c_file(unclosed_c, tmp_path)
        assert len(unclosed_errs) == 1
        assert "Unclosed '{' brace block" in unclosed_errs[0]

    bad_exempt_c = write_text(
        tmp_path / "systems" / "demo" / "fw" / "bad_ex.c",
        "// Purpose: bad\n// code-gate: allow-target-compiler ()\nint ok(void) { return '{'; }\n",
    )
    # An empty `()` justification invalidates `allow-target-compiler`, falling through to requiring `gcc`/`clang`.
    with monkeypatch.context() as mp:
        mp.setattr(check_code.shutil, "which", lambda _n: None)
        assert "Missing required C compiler" in "\n".join(check_code.check_rtl_or_c_file(bad_exempt_c, tmp_path))

    seen_cmds, ok_run = _make_runner()
    with monkeypatch.context() as mp:
        mp.setattr(check_code.shutil, "which", lambda n: "/bin/gcc" if n == "gcc" else None)
        mp.setattr(check_code.subprocess, "run", ok_run)
        assert check_code.check_rtl_or_c_file(bad_exempt_c, tmp_path) == []
        assert "-Werror" in seen_cmds[-1]

    asm_file = write_text(tmp_path / "systems" / "demo" / "fw" / "boot.S", "reset:\n  nop\n")
    assert "Missing top contract header" in "\n".join(check_code.check_rtl_or_c_file(asm_file, tmp_path))


def test_check_code_sv_and_c_exact_boundaries(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify exact 80L pass vs 81L fail boundaries for SV/C scanners plus block-comment verilator lint_off."""
    # Framing overhead is 2 lines (`always_ff ... begin` + `end`; `int f(void) {` + `}`).
    sv_80_body = "\n".join("      q <= q + 1;" for _ in range(SPEC_MAX_FUNC_LINES - 2))
    sv_81_body = "\n".join("      q <= q + 1;" for _ in range(SPEC_MAX_FUNC_LINES - 1))
    sv_bound = write_text(
        tmp_path / "systems" / "demo" / "rtl" / "bound.sv",
        "// Purpose: exact boundary\n// Clock Domain: clk\n\n/* verilator lint_off WIDTH */\n"
        f"module b(input logic clk);\n  always_ff @(posedge clk) begin\n{sv_80_body}\n  end\n"
        f"  always_comb begin\n{sv_81_body}\n  end\nendmodule\n",
    )
    c_80_body = "\n".join("  x += 1;" for _ in range(SPEC_MAX_FUNC_LINES - 2))
    c_81_body = "\n".join("  x += 1;" for _ in range(SPEC_MAX_FUNC_LINES - 1))
    c_bound = write_text(
        tmp_path / "systems" / "demo" / "fw" / "bound.c",
        "// Purpose: exact boundary\n// code-gate: allow-target-compiler (boundary fixture)\n"
        f"int ok80(int x) {{\n{c_80_body}\n}}\nint bad81(int x) {{\n{c_81_body}\n}}\n",
    )
    _, ok_run = _make_runner()
    with monkeypatch.context() as mp:
        mp.setattr(check_code.shutil, "which", lambda n: f"/bin/{n}" if n == "verilator" else None)
        mp.setattr(check_code.subprocess, "run", ok_run)
        sv_errs = check_code.check_rtl_or_c_file(sv_bound, tmp_path)
        assert len(sv_errs) == 2
        sv_joined = "\n".join(sv_errs)
        assert "Unexplained 'verilator lint_off'" in sv_joined
        assert f"SystemVerilog 'always_comb' block is {SPEC_MAX_FUNC_LINES + 1} lines" in sv_joined
        assert "always_ff" not in sv_joined

        c_errs = check_code.check_rtl_or_c_file(c_bound, tmp_path)
        assert len(c_errs) == 1
        assert f"C function 'bad81' is {SPEC_MAX_FUNC_LINES + 1} lines" in c_errs[0]
        assert "ok80" not in c_errs[0]


def test_check_code_python_comments_and_union_returns(tmp_path: Path) -> None:
    """Verify Python tokenized comments (with // and form-feeds), multiline string gate isolation, and union fallbacks."""
    py_edge = write_text(
        tmp_path / "scripts" / "edge.py",
        '"""Edge cases."""\nfrom typing import Optional\n\n'
        "# Keep pragma inside `(...)` after `//` floor division so `//` is never parsed as a Python comment.\n"
        "VAL = (\n    10\n    // 2\n    # type: ignore\n)\n"
        "# Form-feed inside multiline string splits str.splitlines() (shifting indices) but not io.StringIO/tokenize.\n"
        'TXT = """x\x0cy"""\n'
        "# Valid explanation comment for the target pragma directly below.\n"
        "EXPLAINED = 1  # type: ignore\n"
        "# Close triple-quoted string on its own line above `bad_union` so string text cannot spoof a preceding gate.\n"
        'FAKE = """\n# code-gate: allow-tuple-return (fake inside string) """\n'
        "def bad_union() -> tuple | None:\n"
        '    """Union with bare tuple falls back to return-stmt inspection."""\n'
        "    return 1, 2, 3\n\n"
        'def bad_opt() -> "Optional[tuple]":\n'
        '    """Stringified Optional[tuple] also falls back."""\n'
        "    return 1, 2, 3\n",
    )
    py_errs = check_code.check_python_file(py_edge, tmp_path)
    assert len(py_errs) == 3
    py_joined = "\n".join(py_errs)
    assert py_joined.count("Unexplained '# noqa'/'# type: ignore'") == 1
    assert "Function 'bad_union' returns a 3-item positional tuple" in py_joined
    assert "Function 'bad_opt' returns a 3-item positional tuple" in py_joined


def test_check_code_shell_substitution_case_and_optend(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify shell nested $((...))/$(...) masking, '--' option terminator, case-arm sourcing, and relative root_dir."""
    # Balanced nested parens inside `"$((...))"` keep outer double quotes intact while preserving trailing `# real`.
    code_arith, cmt_arith = check_code._split_sh_code_and_comment('echo "$(( (1 + 2) ))" # real')
    assert cmt_arith == "# real"
    assert "echo " in code_arith
    assert "# real" not in code_arith

    # Nested `( ... )` and inner quotes inside `"$(...)"` preserve outer double-quote masking for trailing `source rel.sh`.
    code_sub, cmt_sub = check_code._split_sh_code_and_comment('echo "$( (echo "# inner") ) source rel.sh" # ok')
    assert cmt_sub == "# ok"
    assert not check_code.CWD_SOURCE_RE.search(code_sub)

    # Unquoted `$(( (1 + 2) ))` pops cleanly on its final `)` so trailing unquoted `source rel.sh` is flagged.
    code_after, cmt_after = check_code._split_sh_code_and_comment("x=$(( (1 + 2) )) && source rel.sh")
    assert cmt_after == ""
    assert check_code.CWD_SOURCE_RE.search(code_after)

    rel_repo = tmp_path / "rel_repo"
    sh_edge = write_text(
        rel_repo / "scripts" / "edge.sh",
        "#!/usr/bin/env bash\nset -euo pipefail\n# Purpose: p\n# Usage: u\n\n"
        'source -- /abs/lib.sh\n'
        'echo "$(true)" . rel_arg\n'
        'case "${1:-}" in\n  foo) source ./rel.sh ;;\nesac\n',
    )
    seen_cmds, ok_run = _make_runner()
    with monkeypatch.context() as mp:
        mp.chdir(tmp_path)
        mp.setattr(check_code.shutil, "which", lambda n: "/bin/shellcheck" if n == "shellcheck" else None)
        mp.setattr(check_code.subprocess, "run", ok_run)
        sh_errs = check_code.check_shell_file(sh_edge, Path("rel_repo"))
        assert len(sh_errs) == 1
        assert "CWD-fragile" in sh_errs[0]
        assert len(seen_cmds) == 2
        assert seen_cmds[0][0] == "bash"


def test_check_code_sv_c_comment_prefixes_and_relative_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify SV block-comment/cover/port stripping, C preprocessor boundary isolation, and relative root_dir resolution."""
    rel_repo = tmp_path / "rel_repo"
    sv_exact_limit_body = "\n".join("      q = 1'b0;" for _ in range(EXACT_LIMIT_SV_BODY_LINES))
    # Unbraced `always_comb cover (1'b1);` before outer generate `else` + 80-line block would exceed 80L if merged.
    sv_edge = write_text(
        rel_repo / "systems" / "demo" / "rtl" / "tb_cover.sv",
        "// Purpose: portless tb with commented port words and immediate cover before generate else\n"
        "/* DUT reference:\n   input logic clk,\n   output logic valid */\n"
        "/* Intentional lint suppression justified in block comment */\n"
        "/* verilator lint_off UNUSEDSIGNAL */\n"
        "module tb_cover;\n  logic q;\n"
        "  if (1)\n    always_comb\n      cover (1'b1);\n"
        f"  else\n    always_comb begin\n{sv_exact_limit_body}\n    end\nendmodule\n",
    )
    # A C preprocessor line (`#define`) between an earlier `// code-gate:` and a function must stop upward comment walk.
    long_c = "\n".join("  x += 1;" for _ in range(SPEC_MAX_FUNC_LINES))
    c_macro_gap = write_text(
        rel_repo / "systems" / "demo" / "fw" / "macro_gap.c",
        "// Purpose: C preprocessor boundary\n// code-gate: allow-target-compiler (test)\n"
        "// code-gate: allow-long-dispatch (applies only above #define)\n"
        "#define MACRO_GAP 1\n"
        f"int macro_gap_fn(int x) {{\n{long_c}\n  return x;\n}}\n",
    )
    fake_verilator = write_text(rel_repo / check_code.TOOLS_VERILATOR, "#!/bin/sh\n")
    seen_cmds, ok_run = _make_runner()
    with monkeypatch.context() as mp:
        mp.chdir(tmp_path)
        mp.setattr(check_code.shutil, "which", lambda _n: None)
        mp.setattr(check_code.subprocess, "run", ok_run)
        assert check_code.check_rtl_or_c_file(sv_edge, Path("rel_repo")) == []
        assert len(seen_cmds) == 1
        assert seen_cmds[0][0] == str(fake_verilator.resolve())
        assert "--lint-only" in seen_cmds[0]
        assert str(sv_edge.resolve()) in seen_cmds[0]

        c_errs = check_code.check_rtl_or_c_file(c_macro_gap, Path("rel_repo"))
        assert len(c_errs) == 1
        assert "C function 'macro_gap_fn' is" in c_errs[0]



