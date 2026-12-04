#!/usr/bin/env python3
"""Validate roadmap/book invariants, sync chapter anchors, and build Markdown outputs.

Purpose:
  Thin CLI entrypoint compiling canonical `roadmap.yaml` and `docs/notation.yaml`
  into `ROADMAP.md`, `README.md`, `docs/CHAPTER_INDEX.md`, `docs/BOOK_LEDGER.md`,
  and `book/notation.md` while validating DAG, chapter, and sync invariants via
  `lib.roadmap_build`.

Usage:
  python3 scripts/build.py           # Sync book anchors and regenerate all compiled docs
  python3 scripts/build.py --check   # Verify zero drift and exit 1 if anything is stale

Outputs:
  Updates `systems/*/chapters/*.md`, `ROADMAP.md`, `README.md`,
  `docs/CHAPTER_INDEX.md`, `docs/BOOK_LEDGER.md`, and `book/notation.md` in default mode.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import chapter_index
import check_book
import sync_book
from lib.cli import print_error_list
from lib.paths import ROOT_DIR, relativize_path
from lib.roadmap_build import (
    PAGES_BOOK_URL,
    VALID_MODES,
    VALID_STATUSES,
    collect_stale_chapter_warnings,
    compute_metrics,
    compute_rules_fingerprint,
    int_to_roman,
    load_roadmap,
    mode_badge,
    render_notation_md,
    render_progress_bar,
    render_readme_md,
    render_roadmap_md,
    status_badge,
    validate_book_appendices,
    validate_roadmap,
)

ROADMAP_YAML_PATH = ROOT_DIR / "roadmap.yaml"
ROADMAP_MD_PATH = ROOT_DIR / "ROADMAP.md"
README_MD_PATH = ROOT_DIR / "README.md"
CHAPTER_INDEX_MD_PATH = ROOT_DIR / "docs" / "CHAPTER_INDEX.md"

__all__ = [
    "CHAPTER_INDEX_MD_PATH",
    "PAGES_BOOK_URL",
    "README_MD_PATH",
    "ROADMAP_MD_PATH",
    "ROADMAP_YAML_PATH",
    "ROOT_DIR",
    "VALID_MODES",
    "VALID_STATUSES",
    "collect_stale_chapter_warnings",
    "compute_metrics",
    "compute_rules_fingerprint",
    "int_to_roman",
    "load_roadmap",
    "main",
    "mode_badge",
    "render_notation_md",
    "render_progress_bar",
    "render_readme_md",
    "render_roadmap_md",
    "status_badge",
    "validate_book_appendices",
    "validate_roadmap",
]


def _build_outputs(data: dict, metrics: dict) -> list[tuple[Path, str]]:
    """Collect `(path, content)` outputs derived from `ROOT_DIR`."""
    outputs: list[tuple[Path, str]] = [
        (ROADMAP_MD_PATH, render_roadmap_md(data, metrics)),
        (README_MD_PATH, render_readme_md(data, metrics)),
        (CHAPTER_INDEX_MD_PATH, chapter_index.render_chapter_index_md(ROOT_DIR)),
        (ROOT_DIR / "docs" / "BOOK_LEDGER.md", chapter_index.render_book_ledger_md(ROOT_DIR)),
    ]
    notation_yaml = ROOT_DIR / "docs" / "notation.yaml"
    if notation_yaml.is_file():
        outputs.append((ROOT_DIR / "book" / "notation.md", render_notation_md(notation_yaml)))
    return outputs


def _write_or_verify_outputs(
    outputs: list[tuple[Path, str]],
    metrics: dict,
    *,
    check_only: bool,
) -> int:
    """Verify up-to-date outputs in `--check` mode or write regenerated docs to disk."""
    summary_prefix = (
        f"OK: Validated {len(metrics['sys_metrics'])} systems, {metrics['total_steps']} steps "
        f"({metrics['total_couch']} couch / {metrics['total_bench']} bench), and "
        f"{metrics['total_approved']} approved"
    )
    if check_only:
        drift = [
            f"{relativize_path(path, ROOT_DIR)} is out of sync"
            for path, content in outputs
            if not path.exists() or path.read_text(encoding="utf-8") != content
        ]
        if drift:
            for item in drift:
                print(f"ERROR: {item}. Run 'python3 scripts/build.py' to regenerate.", file=sys.stderr)
            return 1
        print(f"{summary_prefix}; chapters, indexes, and docs are 100% in sync.")
        return 0

    for path, content in outputs:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    print(f"{summary_prefix}; generated ROADMAP.md, README.md, indexes, and notation.")
    return 0


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for validating invariants and syncing/generating Markdown docs."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Validate invariants and verify compiled docs/chapters are up to date without writing.",
    )
    args = parser.parse_args([] if argv is None else argv)

    try:
        data = load_roadmap(ROADMAP_YAML_PATH)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    errors = validate_roadmap(data, ROOT_DIR)
    if errors:
        return print_error_list("Roadmap invariant validation FAILED:", errors)

    if not args.check:
        _, sync_errs = sync_book.sync_all_chapters(ROOT_DIR, check_only=False)
        if sync_errs:
            return print_error_list("Textbook sync FAILED:", sync_errs)

    book_errors, _, _ = check_book.validate_chapters(ROOT_DIR)
    if book_errors:
        return print_error_list("Textbook invariant validation FAILED:", book_errors)

    for warn in collect_stale_chapter_warnings(data, ROOT_DIR):
        print(f"WARNING: {warn}", file=sys.stderr)

    metrics = compute_metrics(data)
    return _write_or_verify_outputs(_build_outputs(data, metrics), metrics, check_only=args.check)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
