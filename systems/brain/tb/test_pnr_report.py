"""Unit tests for `systems/brain/scripts/check_pnr_report.py`.

Purpose:
  Verify utilization formatting (`LUT4` and `LUT` fallback, `DFF`, `IOB`),
  `max(target_mhz, constraint)` enforcement in both directions, multi-clock
  partial failure, exact `achieved == required` boundary closure, malformed JSON
  rejection, and CLI argument handling without running `nextpnr-himbaechel`.

Usage:
  pytest -v systems/brain/tb/test_pnr_report.py

Invariants:
  - Fails fast on invalid CLI arguments, non-finite/non-positive `target_mhz`,
    missing/empty bitstreams, malformed report schemas, or any failing clock.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

BRAIN_SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
if str(BRAIN_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(BRAIN_SCRIPTS_DIR))

from check_pnr_report import main, validate_pnr_report  # noqa: E402 — sys.path adjusted for brain/scripts


def test_validate_pnr_report_pass_boundary_and_lut_fallback(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify exact equality closure, `LUT` fallback utilization, `DFF`/`IOB`, and CLI success."""
    report_file = tmp_path / "demo.report.json"
    fs_file = tmp_path / "demo.fs"
    fs_file.write_bytes(b"\x01\x02\x03\x04")
    report_file.write_text(
        json.dumps(
            {
                "utilization": {
                    "LUT": {"used": 120, "available": 20736},
                    "DFF": {"used": 80, "available": 15552},
                    "IOB": {"used": 8},
                },
                "fmax": {
                    "clk_exact": {"achieved": 27.0, "constraint": 27.0},
                    "clk_fast": {"achieved": 60.0, "constraint": 50.0},
                },
            }
        ),
        encoding="utf-8",
    )

    lines = validate_pnr_report(report_file, 27.0, fs_file)
    assert lines[0] == "[build_bitstream] Utilization : LUT4=120/20736, DFF=80/15552, IOB=8"
    assert "clk_exact achieved=27.00 MHz (target >= 27.00 MHz) [PASS]" in lines[1]
    assert "clk_fast achieved=60.00 MHz (target >= 50.00 MHz) [PASS]" in lines[2]
    assert "(4 bytes)" in lines[3]

    assert main([str(report_file), "27", str(fs_file)]) == 0
    assert "[PASS]" in capsys.readouterr().out


def test_validate_pnr_report_max_constraint_and_multi_clock_failure(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify `max(target_mhz, constraint)` binds both ways and one failing clock fails all."""
    report_file = tmp_path / "multi.report.json"
    fs_file = tmp_path / "multi.fs"
    fs_file.write_bytes(b"\xAA\xBB")

    # 1. `target_mhz` (50.0) > `constraint` (27.0): `achieved=40.0` beats constraint but must FAIL.
    report_file.write_text(
        json.dumps(
            {
                "utilization": {"LUT4": {"used": 10, "available": 100}},
                "fmax": {"clk_a": {"achieved": 40.0, "constraint": 27.0}},
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Timing closure failed"):
        validate_pnr_report(report_file, 50.0, fs_file)

    # 2. `constraint` (50.0) > `target_mhz` (27.0) on `clk_b` while `clk_a` passes: must FAIL.
    report_file.write_text(
        json.dumps(
            {
                "utilization": {"LUT4": {"used": 10, "available": 100}},
                "fmax": {
                    "clk_a": {"achieved": 80.0, "constraint": 27.0},
                    "clk_b": {"achieved": 40.0, "constraint": 50.0},
                },
            }
        ),
        encoding="utf-8",
    )
    assert main([str(report_file), "27", str(fs_file)]) == 1
    assert "Timing closure failed" in capsys.readouterr().err


def test_validate_pnr_report_error_paths(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Verify invalid target_mhz, missing files, malformed JSON schemas, and bad CLI args."""
    report_file = tmp_path / "bad.report.json"
    fs_file = tmp_path / "bad.fs"

    for bad_mhz in (0.0, -5.0, float("nan"), float("inf")):
        with pytest.raises(ValueError, match="target_mhz"):
            validate_pnr_report(report_file, bad_mhz, fs_file)

    with pytest.raises(ValueError, match="Missing or empty"):
        validate_pnr_report(report_file, 27.0, fs_file)

    fs_file.write_bytes(b"")
    with pytest.raises(ValueError, match="Missing or empty"):
        validate_pnr_report(report_file, 27.0, fs_file)

    fs_file.write_bytes(b"\xFF")
    bad_payloads: tuple[object, ...] = (
        [],
        {"utilization": {}, "fmax": {}},
        {"utilization": [], "fmax": {"clk": {"achieved": 30.0}}},
        {"utilization": {}, "fmax": {"clk": "not-a-dict"}},
        {"utilization": {}, "fmax": {"clk": {"achieved": None, "constraint": 27.0}}},
    )
    for payload in bad_payloads:
        report_file.write_text(json.dumps(payload), encoding="utf-8")
        assert main([str(report_file), "27", str(fs_file)]) == 1

    assert main([str(report_file), "not-a-number", str(fs_file)]) == 1
    assert main([str(tmp_path / "missing.json"), "27", str(fs_file)]) == 1
    assert main(["only_one_arg"]) == 2
    assert capsys.readouterr().err
