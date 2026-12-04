#!/usr/bin/env python3
"""Fetch and normalize GitHub PR review comments into structured calibration records.

Purpose:
  Thin CLI entrypoint delegating PR inline thread, review summary, and conversation
  comment normalization and `eyes` reaction acknowledgment to `lib.feedback`.

Usage:
  python3 scripts/harvest_feedback.py --pr 3
  python3 scripts/harvest_feedback.py --pr 3 --ack-eyes --out /tmp/apex-feedback/pr-3.json
  python3 scripts/harvest_feedback.py --pr 3 --since 2026-11-24T00:00:00Z --after-review-id 100

Outputs:
  Prints a readable Markdown feedback checklist to stdout and optionally writes
  normalized JSON to `--out`; exits 1 on missing `gh` CLI or API errors.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from lib.cli import write_json_output
from lib.feedback import (
    ack_feedback_eyes,
    format_feedback_markdown,
    normalize_pr_feedback,
)
from lib.github_api import resolve_repo_slug


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for harvesting PR feedback into calibration formats."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--pr", type=int, required=True, help="Pull request number.")
    parser.add_argument(
        "--repo", default=None, help="Optional owner/repo (defaults to active gh repo)."
    )
    parser.add_argument("--out", type=Path, default=None, help="Optional JSON output file path.")
    parser.add_argument(
        "--include-bots", action="store_true", help="Include bot-authored comments."
    )
    parser.add_argument(
        "--include-resolved", action="store_true", help="Include resolved inline threads."
    )
    parser.add_argument(
        "--ack-eyes",
        action="store_true",
        help="Post GitHub 'eyes' reactions on picked-up items.",
    )
    parser.add_argument(
        "--since",
        default=None,
        help="Only keep items/threads active at or after ISO-8601 timestamp.",
    )
    parser.add_argument(
        "--after-review-id",
        type=int,
        default=None,
        help="Skip review summary entries with numeric ID <= this value.",
    )
    args = parser.parse_args(argv)

    try:
        repo = resolve_repo_slug(args.repo)
        items = normalize_pr_feedback(
            repo,
            args.pr,
            include_bots=args.include_bots,
            include_resolved=args.include_resolved,
            since=args.since,
            after_review_id=args.after_review_id,
        )
        if args.out is not None:
            write_json_output(
                {"pr": args.pr, "repo": repo, "items": [item.to_dict() for item in items]},
                args.out,
            )
        if args.ack_eyes and items:
            ack_feedback_eyes(repo, items)
    except (RuntimeError, ValueError, json.JSONDecodeError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(format_feedback_markdown(args.pr, items))
    return 0


if __name__ == "__main__":
    sys.exit(main())
