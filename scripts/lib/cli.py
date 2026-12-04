"""Consistent CLI diagnostic formatting and JSON serialization helpers.

Purpose:
  Standardize bulleted error reporting to stderr (`print_error_list`) and
  formatted JSON output (`write_json_output`) across Apex automation CLIs.

Usage:
  from lib.cli import print_error_list, write_json_output

Invariants:
  - `print_error_list` writes strictly to `sys.stderr` and returns exit code `1`.
  - `write_json_output` creates missing parent directories when writing to `--out`.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from pathlib import Path


def print_error_list(header: str, errors: Sequence[str]) -> int:
    """Print `header` and bulleted `errors` to stderr and return exit code 1."""
    print(header, file=sys.stderr)
    for err in errors:
        print(f"  - {err}", file=sys.stderr)
    return 1


def write_json_output(payload: object, out_path: Path | None = None) -> None:
    """Serialize `payload` as formatted JSON to `out_path` or stdout."""
    encoded = json.dumps(payload, indent=2) + "\n"
    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(encoded, encoding="utf-8")
    else:
        print(encoded, end="")
