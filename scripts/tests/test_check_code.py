#!/usr/bin/env python3
"""Unit tests for `scripts/check_code.py` and `scripts/lib/code_lint/` static gates.

Purpose:
  Verify Python AST docstrings, `<= 80` line function/block boundaries, tuple returns,
  local imports, test asserts, Ruff/Mypy runners, Bash strict-mode/quote/CWD rules,
  SystemVerilog `always*` block limits, C headers/functions, and Assembly headers.

Usage:
  uv run --with-requirements requirements-dev.txt pytest -v scripts/tests/test_check_code.py

Invariants:
  - Runs strictly in `tmp_path` with zero cross-module `_private` accesses.
"""

from __future__ import annotations

import shutil
from collections.abc import Callable
from pathlib import Path

import check_code
import pytest

from tests.conftest import FakeProc, write_text

# Independent line-count constants derived from the documented 80-line spec cap.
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
    expected_lines = OVER_LIMIT_BODY_LINES + 2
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

    monkeypatch.setattr(check_code, "run_ruff", lambda _py, _root: [])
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
    write_text(
        tmp_path / "scripts" / "clean_mod.py",
        '"""Module.\n\nPurpose:\n  P.\nUsage:\n  U.\nInvariants:\n  I.\n"""\n'
        "def ok_fn() -> int:\n"
        '    """Return one."""\n'
        "    return 1\n",
    )
    assert check_code.main([]) == 0
    monkeypatch.setattr(check_code, "run_ruff", lambda _py, _root: ["injected-ruff-err"])
    monkeypatch.setattr(check_code, "run_mypy", lambda _py, _root: [])
    assert check_code.run_checks(tmp_path) == (["injected-ruff-err"], 2)
    assert check_code.run_checks() == (["injected-ruff-err"], 2)


def test_check_code_syntax_errors_and_tool_wrappers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify check_code syntax diagnostics, explicit file collection, and failing Ruff/Verilator wrappers."""
    syn_err = write_text(tmp_path / "scripts" / "broken.py", "def oops(:\n")
    assert "Python syntax error" in "\n".join(check_code.check_python_file(syn_err, tmp_path))
    assert check_code.collect_target_files(tmp_path, [str(syn_err)]) == ([syn_err.resolve()], [])

    seen_cmds, fail_run = _make_runner(returncode=1, stdout="tool-err")
    with monkeypatch.context() as mp:
        mp.setattr(check_code.subprocess, "run", fail_run)
        mp.setattr(check_code.shutil, "which", lambda name: f"/bin/{name}" if name in {"ruff", "verilator"} else None)
        ruff_errs = "\n".join(check_code.run_ruff([syn_err], tmp_path))
        assert "ruff check failed" in ruff_errs
        assert "tool-err" in ruff_errs
        assert seen_cmds[-1][:2] == ["/bin/ruff", "check"]
        sv = write_text(tmp_path / "systems" / "demo" / "rtl" / "c.sv", "// Purpose: demo\nmodule c; endmodule\n")
        ver_errs = "\n".join(check_code.check_rtl_or_c_file(sv, tmp_path))
        assert "verilator --lint-only failed" in ver_errs
        assert "tool-err" in ver_errs
        assert "--lint-only" in seen_cmds[-1]
        mp.setattr(check_code.shutil, "which", lambda name: "/bin/uv" if name == "uv" else None)
        uv_errs = "\n".join(check_code.run_ruff([syn_err], tmp_path))
        assert "ruff check failed" in uv_errs
        assert seen_cmds[-1][:5] == ["/bin/uv", "run", "--with", "ruff", "ruff"]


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
        assert "Missing required linter 'ruff'" in "\n".join(check_code.run_ruff([bad_py], tmp_path))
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
        assert "Missing required type-checker 'mypy'" in "\n".join(check_code.run_mypy([taut_test], tmp_path))

        mp.setattr(check_code.shutil, "which", lambda n: f"/bin/{n}" if n in {"mypy", "uv"} else None)
        mp.setattr(check_code.subprocess, "run", ok_run)
        assert check_code.run_mypy([taut_test], tmp_path) == []
        assert seen_cmds[-1][:2] == ["/bin/uv", "run"]
        assert "cocotb" in seen_cmds[-1]
        assert "types-PyYAML" in seen_cmds[-1]

        venv_py = write_text(tmp_path / ".tools" / ".venv" / "bin" / "python", "")
        mp.setattr(check_code.shutil, "which", lambda n: "/bin/mypy" if n == "mypy" else None)
        assert check_code.run_mypy([taut_test], tmp_path) == []
        assert "--python-executable" in seen_cmds[-1]
        assert str(venv_py) in seen_cmds[-1]

        mp.setattr(check_code.subprocess, "run", lambda *a, **kw: FakeProc([], 1, "bad type", ""))
        assert "mypy type check failed" in "\n".join(check_code.run_mypy([taut_test], tmp_path))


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
        assert check_code.rtl_search_dirs(ext_sv, tmp_path / "systems") == [ext_dir.resolve()]


def test_check_code_c_header_and_asm_gates(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify C header guards, `.h`/`.c` multiline function-length checks, `-Werror`, and ASM headers."""
    long_c = "\n".join("  x += 1;" for _ in range(OVER_LIMIT_BODY_LINES))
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
    code_arith, cmt_arith = check_code.split_sh_code_and_comment('echo "$(( (1 + 2) ))" # real')
    assert cmt_arith == "# real"
    assert "echo " in code_arith
    assert "# real" not in code_arith

    code_sub, cmt_sub = check_code.split_sh_code_and_comment('echo "$( (echo "# inner") ) source rel.sh" # ok')
    assert cmt_sub == "# ok"
    assert not check_code.CWD_SOURCE_RE.search(code_sub)

    code_after, cmt_after = check_code.split_sh_code_and_comment("x=$(( (1 + 2) )) && source rel.sh")
    assert cmt_after == ""
    assert check_code.CWD_SOURCE_RE.search(code_after)
    assert not check_code.CWD_SOURCE_RE.search("source  /abs/lib.sh")
    assert not check_code.CWD_SOURCE_RE.search('source  "$VAR"')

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
