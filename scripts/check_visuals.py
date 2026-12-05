#!/usr/bin/env python3
"""Headless Chromium visual, layout, Mermaid SVG, math, and WCAG contrast gate.

Purpose:
  Thin CLI entrypoint delegating VitePress static serving and headless Chromium
  verification across desktop and mobile viewports to `lib.visual_lint`.

Usage:
  uv run --with playwright python3 scripts/check_visuals.py
  uv run --with playwright python3 scripts/check_visuals.py --screenshot-dir .cache/visual-audit /brain/01_digital_silicon_and_fpga_architecture

Outputs:
  Writes optional PNG snapshots to `--screenshot-dir`; exits 0 on pass or 1 with
  per-route visual violation diagnostics on failure.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from lib.cli import print_error_list
from lib.paths import ROOT_DIR
from lib.visual_lint import DEFAULT_BASE, DEFAULT_DIST, audit_pages, discover_routes


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for headless Chromium VitePress visual verification."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--dist", type=Path, default=DEFAULT_DIST, help="Path to built VitePress dist directory."
    )
    parser.add_argument(
        "--base", default=DEFAULT_BASE, help=f"VitePress base path prefix (default: {DEFAULT_BASE})."
    )
    parser.add_argument(
        "--screenshot-dir",
        type=Path,
        default=None,
        help="Optional directory to save light/dark viewport PNG screenshots.",
    )
    parser.add_argument(
        "routes",
        nargs="*",
        help="Optional explicit routes (defaults to auto-discovered site routes).",
    )
    args = parser.parse_args([] if argv is None else argv)

    routes = args.routes or discover_routes(ROOT_DIR)
    errors = audit_pages(args.dist, args.base, routes, args.screenshot_dir)
    if errors:
        return print_error_list("Visual verification FAILED:", errors)
    print(
        f"OK: Verified {len(routes)} page(s) across desktop/mobile viewports with zero layout, SVG, or contrast defects."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
