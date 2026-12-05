#!/usr/bin/env python3
"""Generate deterministic, sharded Pass-3 clean-room review plans for chapters and code.

Purpose:
  Thin CLI entrypoint delegating chapter/code sharding, Prior-Section Ledger
  compilation, unified diff patch generation, and frozen Pass-3 prompts to
  `lib.review_plan`.

Usage:
  python3 scripts/build_review_plan.py --chapter systems/brain/chapters/01_digital_silicon_and_fpga_architecture.md
  python3 scripts/build_review_plan.py --code systems/brain/sim/oracle.py --base-ref HEAD~1
  python3 scripts/build_review_plan.py --chapter <chap> --base-ref <pre_fix> --changed-since <r1_sha>

Outputs:
  Prints a readable Markdown manifest of shards, seams, and frozen prompts (or JSON with `--json`).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path

from lib.paths import ROOT_DIR
from lib.review_plan import (
    DEFAULT_OVERLAP_LINES,
    DEFAULT_TARGET_LINES,
    MAX_LEDGER_ITEMS,
    ReviewPlan,
    ShardSpec,
    SubagentTask,
    format_plan_markdown,
)
from lib.review_plan import (
    build_review_plan as _build_review_plan,
)

__all__ = [
    "DEFAULT_OVERLAP_LINES",
    "DEFAULT_TARGET_LINES",
    "MAX_LEDGER_ITEMS",
    "ROOT_DIR",
    "ReviewPlan",
    "ShardSpec",
    "SubagentTask",
    "build_review_plan",
    "format_plan_markdown",
    "main",
]


def build_review_plan(
    chapter_path: Path | None = None,
    *,
    code_paths: list[Path] | None = None,
    root_dir: Path | None = None,
    target_lines: int = DEFAULT_TARGET_LINES,
    overlap_lines: int = DEFAULT_OVERLAP_LINES,
    base_ref: str | None = None,
    changed_since: str | None = None,
    allow_stale_index: bool = False,
    max_ledger_items: int | None = None,
    run_fn: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> ReviewPlan:
    """Delegate plan compilation while honoring module-level `MAX_LEDGER_ITEMS` and `subprocess.run` overrides."""
    return _build_review_plan(
        chapter_path,
        code_paths=code_paths,
        root_dir=ROOT_DIR if root_dir is None else root_dir,
        target_lines=target_lines,
        overlap_lines=overlap_lines,
        base_ref=base_ref,
        changed_since=changed_since,
        allow_stale_index=allow_stale_index,
        max_ledger_items=MAX_LEDGER_ITEMS if max_ledger_items is None else max_ledger_items,
        run_fn=subprocess.run if run_fn is None else run_fn,
    )


def main(argv: list[str] | None = None) -> int:
    """CLI entry point generating deterministic sharded textbook and code review manifests."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--chapter", default=None, help="Path to textbook chapter Markdown file.")
    parser.add_argument("--code", nargs="+", default=None, help="Code, RTL, C, script, or Vue files to audit.")
    parser.add_argument("--base-ref", default=None, help="Optional pre-fix git ref for Diff Regression Guardian.")
    parser.add_argument("--changed-since", default=None, help="Optional Round-r git ref for scoped Round r+1 re-convergence.")
    parser.add_argument("--allow-stale-index", action="store_true", help="Bypass docs/CHAPTER_INDEX.md freshness check.")
    parser.add_argument("--target-lines", type=int, default=DEFAULT_TARGET_LINES, help="Max primary lines per shard.")
    parser.add_argument("--overlap-lines", type=int, default=DEFAULT_OVERLAP_LINES, help="Boundary overlap line count.")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON instead of Markdown.")
    args = parser.parse_args(argv)

    try:
        plan = build_review_plan(
            Path(args.chapter) if args.chapter else None,
            code_paths=[Path(c) for c in args.code] if args.code else None,
            root_dir=ROOT_DIR,
            target_lines=args.target_lines,
            overlap_lines=args.overlap_lines,
            base_ref=args.base_ref,
            changed_since=args.changed_since,
            allow_stale_index=args.allow_stale_index,
        )
    except (FileNotFoundError, RuntimeError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(asdict(plan), indent=2))
    else:
        print(format_plan_markdown(plan))
    return 0


if __name__ == "__main__":
    sys.exit(main())
