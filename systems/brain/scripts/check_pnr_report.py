#!/usr/bin/env python3
"""Parse a `nextpnr-himbaechel` JSON report, print utilization, and verify timing closure.

Purpose:
  Validate FPGA bitstream build artifacts and enforce `achieved >= max(target_mhz, constraint)`
  across every clock domain reported by `nextpnr-himbaechel --report`.

Usage:
  python3 systems/brain/scripts/check_pnr_report.py <report.json> <target_mhz> <bitstream.fs>

Invariants:
  - Fails fast with non-zero exit status if `target_mhz` is non-finite/non-positive,
    the bitstream file is missing/empty, report fields are malformed, no clock `fmax`
    entries are reported, or any clock misses its MHz target.
"""

from __future__ import annotations

import json
import math
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

EXPECTED_ARG_COUNT = 3


@dataclass(frozen=True, slots=True)
class ClockTimingResult:
    """Measured clock frequency vs. required target constraint in MHz."""

    clock_name: str
    achieved_mhz: float
    required_mhz: float
    passed: bool


def _as_mapping(value: object, label: str) -> dict[str, object]:
    """Ensure `value` is a JSON object mapping, raising `ValueError` otherwise."""
    if not isinstance(value, dict):
        raise ValueError(f"Expected JSON object for {label}")
    return value


def _as_optional_mapping(value: object, label: str) -> dict[str, object]:
    """Return `value` as a dict when present, or `{}` when omitted/`None`."""
    if value is None:
        return {}
    return _as_mapping(value, label)


def _as_finite_float(value: object, label: str) -> float:
    """Parse numeric `value` into a finite float, rejecting booleans, nulls, and NaN/inf."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"Expected numeric value for {label}, got {value!r}")
    parsed = float(value)
    if not math.isfinite(parsed):
        raise ValueError(f"Expected finite value for {label}, got {value!r}")
    return parsed


def validate_pnr_report(report_path: Path, target_mhz: float, fs_path: Path) -> list[str]:
    """Validate bitstream file and `nextpnr` JSON report, returning summary lines or raising `ValueError`."""
    if not math.isfinite(target_mhz) or target_mhz <= 0.0:
        raise ValueError(f"target_mhz must be finite and > 0, got {target_mhz}")
    if not fs_path.is_file() or fs_path.stat().st_size == 0:
        raise ValueError(f"Missing or empty bitstream file: {fs_path}")

    report = _as_mapping(json.loads(report_path.read_text(encoding="utf-8")), "nextpnr report")
    util = _as_optional_mapping(report.get("utilization"), "utilization")
    lut_raw = util.get("LUT4") if util.get("LUT4") is not None else util.get("LUT")
    lut_info = _as_optional_mapping(lut_raw, "utilization.LUT4/LUT")
    dff_info = _as_optional_mapping(util.get("DFF"), "utilization.DFF")
    iob_info = _as_optional_mapping(util.get("IOB"), "utilization.IOB")

    lut_used = lut_info.get("used", "?")
    lut_avail = lut_info.get("available", "?")
    dff_used = dff_info.get("used", "?")
    dff_avail = dff_info.get("available", "?")
    iob_used = iob_info.get("used", "?")

    fmax_map = report.get("fmax")
    if not isinstance(fmax_map, dict) or not fmax_map:
        raise ValueError("nextpnr report contains no clock fmax entries.")

    lines = [
        f"[build_bitstream] Utilization : LUT4={lut_used}/{lut_avail}, DFF={dff_used}/{dff_avail}, IOB={iob_used}"
    ]
    results: list[ClockTimingResult] = []
    for clk_name, raw_info in sorted(fmax_map.items()):
        info = _as_mapping(raw_info, f"fmax.{clk_name}")
        achieved = _as_finite_float(info.get("achieved", 0.0), f"fmax.{clk_name}.achieved")
        raw_constraint = info.get("constraint", target_mhz)
        constraint = _as_finite_float(raw_constraint, f"fmax.{clk_name}.constraint")
        required = max(target_mhz, constraint)
        passed = achieved >= required
        results.append(ClockTimingResult(str(clk_name), achieved, required, passed))
        status = "PASS" if passed else "FAIL"
        lines.append(
            f"[build_bitstream] Timing      : {clk_name} achieved={achieved:.2f} MHz "
            f"(target >= {required:.2f} MHz) [{status}]"
        )

    if any(not item.passed for item in results):
        raise ValueError("Timing closure failed on one or more clock domains.")
    lines.append(f"[build_bitstream] Bitstream   : {fs_path} ({fs_path.stat().st_size} bytes)")
    return lines


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint parsing `<report.json> <target_mhz> <bitstream.fs>`."""
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != EXPECTED_ARG_COUNT:
        print(
            "Usage: check_pnr_report.py <report.json> <target_mhz> <bitstream.fs>",
            file=sys.stderr,
        )
        return 2
    report_path, target_raw, fs_path = Path(args[0]), args[1], Path(args[2])
    try:
        target_mhz = float(target_raw)
        lines = validate_pnr_report(report_path, target_mhz, fs_path)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    for line in lines:
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
