"""Progress metrics aggregation, badge formatters, and progress bars for `roadmap.yaml`.

Purpose:
  Aggregate per-subsystem and per-phase completion statistics (`couch` vs. `bench`),
  detect the next active step, and format uniform progress bars and status badges.

Usage:
  from lib.roadmap_build.metrics import compute_metrics, mode_badge, render_progress_bar, status_badge

Invariants:
  - Pure stdlib-only with zero PyYAML or third-party dependencies.
"""

from __future__ import annotations

from collections import defaultdict

from lib.enums import StepMode, StepStatus


def render_progress_bar(pct: float, width: int = 12) -> str:
    """Render a Unicode block progress bar for percentage `pct` at `width` cells."""
    filled = round(max(0.0, min(100.0, pct)) / 100.0 * width)
    return "█" * filled + "░" * (width - filled)


def status_badge(status: str) -> str:
    """Return human-friendly emoji badge string for step `status`."""
    badges: dict[str, str] = {
        StepStatus.APPROVED: "✅ Approved",
        StepStatus.IN_REVIEW: "🔍 In Review",
        StepStatus.PENDING: "⬜ Pending",
    }
    if status not in badges:
        raise ValueError(f"Invalid step status '{status}' (expected one of {sorted(str(k) for k in badges)})")
    return badges[status]


def mode_badge(mode: str) -> str:
    """Return human-friendly emoji badge string for `couch` vs. `bench` step mode."""
    badges: dict[str, str] = {StepMode.COUCH: "🛋️ Couch", StepMode.BENCH: "🔧 Bench"}
    if mode not in badges:
        raise ValueError(f"Invalid step mode '{mode}' (expected one of {sorted(str(k) for k in badges)})")
    return badges[mode]


def _compute_system_metric(
    sys_obj: dict, s_steps: list[dict], steps_by_phase: dict[str, list[dict]]
) -> dict:
    """Aggregate completion counts and per-phase statistics for one system."""
    approved = sum(1 for s in s_steps if s["status"] == StepStatus.APPROVED)
    in_review = sum(1 for s in s_steps if s["status"] == StepStatus.IN_REVIEW)
    couch = sum(1 for s in s_steps if s["mode"] == StepMode.COUCH)
    couch_done = sum(1 for s in s_steps if s["mode"] == StepMode.COUCH and s["status"] == StepStatus.APPROVED)
    bench = sum(1 for s in s_steps if s["mode"] == StepMode.BENCH)
    bench_done = sum(1 for s in s_steps if s["mode"] == StepMode.BENCH and s["status"] == StepStatus.APPROVED)

    pct = (approved / len(s_steps) * 100.0) if s_steps else 0.0
    if approved == len(s_steps):
        sys_status = "completed"
    elif approved > 0 or in_review > 0:
        sys_status = "in_progress"
    else:
        sys_status = "ready" if not sys_obj.get("depends_on") else "queued"

    phase_stats = []
    for phase in sys_obj["phases"]:
        ps = steps_by_phase[phase["id"]]
        p_done = sum(1 for s in ps if s["status"] == StepStatus.APPROVED)
        phase_stats.append(
            {
                "id": phase["id"],
                "name": phase["name"],
                "total": len(ps),
                "done": p_done,
                "couch": sum(1 for s in ps if s["mode"] == StepMode.COUCH),
                "bench": sum(1 for s in ps if s["mode"] == StepMode.BENCH),
                "pct": (p_done / len(ps) * 100.0) if ps else 0.0,
                "steps": ps,
            }
        )

    return {
        "system": sys_obj,
        "total": len(s_steps),
        "approved": approved,
        "in_review": in_review,
        "couch": couch,
        "couch_done": couch_done,
        "bench": bench,
        "bench_done": bench_done,
        "pct": pct,
        "status": sys_status,
        "next_step": next((s for s in s_steps if s["status"] != StepStatus.APPROVED), None),
        "phases": phase_stats,
    }


def compute_metrics(data: dict) -> dict:
    """Compute progress metrics per system, phase, and across the entire robot."""
    steps = data["steps"]
    steps_by_sys: dict[str, list[dict]] = defaultdict(list)
    steps_by_phase: dict[str, list[dict]] = defaultdict(list)
    for st in steps:
        steps_by_sys[st["system"]].append(st)
        steps_by_phase[st["phase"]].append(st)

    sys_metrics = [
        _compute_system_metric(sys_obj, steps_by_sys[sys_obj["id"]], steps_by_phase)
        for sys_obj in data["systems"]
    ]
    total_couch = sum(sm["couch"] for sm in sys_metrics)
    total_approved = sum(sm["approved"] for sm in sys_metrics)

    active_step = next((s for s in steps if s["status"] == StepStatus.IN_REVIEW), None)
    if active_step is None:
        active_step = next((s for s in steps if s["status"] == StepStatus.PENDING), None)

    parts = [p for p in ((data.get("book") or {}).get("parts") or []) if isinstance(p, dict)]
    book_chapters = sum(len(p.get("chapters") or []) for p in parts)

    return {
        "total_steps": len(steps),
        "total_approved": total_approved,
        "total_in_review": sum(sm["in_review"] for sm in sys_metrics),
        "total_couch": total_couch,
        "total_couch_done": sum(sm["couch_done"] for sm in sys_metrics),
        "total_bench": sum(sm["bench"] for sm in sys_metrics),
        "total_bench_done": sum(sm["bench_done"] for sm in sys_metrics),
        "pct_total": (total_approved / len(steps) * 100.0) if steps else 0.0,
        "pct_couch": (total_couch / len(steps) * 100.0) if steps else 0.0,
        "book_parts": len(parts),
        "book_chapters": book_chapters,
        "sys_metrics": sys_metrics,
        "active_step": active_step,
    }
