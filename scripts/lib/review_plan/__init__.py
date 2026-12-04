"""Public exports for deterministic Pass-3 chapter and code review planning.

Purpose:
  Provide a clean internal boundary for `scripts/build_review_plan.py`.

Usage:
  from lib.review_plan import ReviewPlan, build_review_plan, format_plan_markdown

Invariants:
  - Pure stdlib-only with zero PyYAML or third-party dependencies.
"""

from __future__ import annotations

from lib.review_plan.models import (
    DEFAULT_OVERLAP_LINES,
    DEFAULT_TARGET_LINES,
    MAX_LEDGER_ITEMS,
    ReviewPlan,
    ShardSpec,
    SubagentTask,
    format_plan_markdown,
)
from lib.review_plan.planner import build_review_plan

__all__ = [
    "DEFAULT_OVERLAP_LINES",
    "DEFAULT_TARGET_LINES",
    "MAX_LEDGER_ITEMS",
    "ReviewPlan",
    "ShardSpec",
    "SubagentTask",
    "build_review_plan",
    "format_plan_markdown",
]
