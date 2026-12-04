#!/usr/bin/env python3
"""Poll a GitHub PR for new human reviews, comments, or merge/close and exit cleanly.

Purpose:
  Thin CLI entrypoint delegating background PR feedback and close-state polling
  to `lib.feedback.watch`.

Usage:
  python3 scripts/watch_pr_feedback.py --pr 9
  python3 scripts/watch_pr_feedback.py --pr 9 --interval 25

Outputs:
  Prints detected feedback items in Markdown (or PR merge/close status) and
  exits 0; exits 1 on invalid CLI arguments or persistent `gh` errors; exits 2
  when `--max-polls` or `--max-duration` (default 3600s / 1 hour) expires with
  no new activity or state transition.
"""

from __future__ import annotations

import argparse
import sys

from lib.enums import WatchExitCode
from lib.feedback.watch import (
    DEFAULT_MAX_CONSECUTIVE_ERRORS,
    DEFAULT_MAX_DURATION_S,
    DEFAULT_POLL_INTERVAL_S,
    validate_watch_params,
    watch_pr_until_feedback,
)
from lib.github_api import resolve_repo_slug


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for polling a GitHub PR until new human activity or close arrives."""
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--pr", type=int, required=True, help="Pull request number.")
    parser.add_argument(
        "--repo", default=None, help="Optional owner/repo (defaults to active gh repo)."
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=DEFAULT_POLL_INTERVAL_S,
        help="Poll interval in seconds.",
    )
    parser.add_argument(
        "--max-polls", type=int, default=None, help="Optional max poll iterations."
    )
    parser.add_argument(
        "--max-duration",
        type=float,
        default=DEFAULT_MAX_DURATION_S,
        help=f"Max idle watch duration in seconds before pausing (default {DEFAULT_MAX_DURATION_S:g}s / 1 hour).",
    )
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        # Map argparse's default exit code 2 to ERROR (1) so TIMEOUT (2) stays unambiguous.
        return WatchExitCode.OK if exc.code in (0, None) else WatchExitCode.ERROR

    try:
        validate_watch_params(
            args.pr,
            args.interval,
            args.max_polls,
            args.max_duration,
            DEFAULT_MAX_CONSECUTIVE_ERRORS,
        )
        repo = resolve_repo_slug(args.repo)
        return watch_pr_until_feedback(
            repo,
            args.pr,
            interval_s=args.interval,
            max_polls=args.max_polls,
            max_duration_s=args.max_duration,
        )
    except (RuntimeError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return WatchExitCode.ERROR


if __name__ == "__main__":
    sys.exit(main())
