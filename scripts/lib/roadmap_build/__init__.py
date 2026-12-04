"""Public exports for roadmap validation, metric computation, and Markdown rendering.

Purpose:
  Provide a cohesive internal library boundary for `scripts/build.py` and `scripts/step.py`.

Usage:
  from lib.roadmap_build import compute_metrics, load_roadmap, validate_roadmap

Invariants:
  - Preserves zero-drift deterministic compilation across `ROADMAP.md`, `README.md`, and `book/notation.md`.
"""

from __future__ import annotations

from lib.roadmap_build.metrics import (
    compute_metrics,
    mode_badge,
    render_progress_bar,
    status_badge,
)
from lib.roadmap_build.render import (
    PAGES_BOOK_URL,
    render_notation_md,
    render_readme_md,
    render_roadmap_md,
)
from lib.roadmap_build.validate import (
    VALID_MODES,
    VALID_STATUSES,
    collect_stale_chapter_warnings,
    compute_rules_fingerprint,
    int_to_roman,
    load_roadmap,
    validate_book_appendices,
    validate_roadmap,
)

__all__ = [
    "PAGES_BOOK_URL",
    "VALID_MODES",
    "VALID_STATUSES",
    "collect_stale_chapter_warnings",
    "compute_metrics",
    "compute_rules_fingerprint",
    "int_to_roman",
    "load_roadmap",
    "mode_badge",
    "render_notation_md",
    "render_progress_bar",
    "render_readme_md",
    "render_roadmap_md",
    "status_badge",
    "validate_book_appendices",
    "validate_roadmap",
]
