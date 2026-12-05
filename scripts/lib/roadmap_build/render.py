"""Compiled Markdown renderers for `ROADMAP.md`, `README.md`, and `book/notation.md`.

Purpose:
  Compile validated `roadmap.yaml` and `docs/notation.yaml` payloads into
  deterministic reader-facing Markdown dashboards and symbol tables.

Usage:
  from lib.roadmap_build.render import render_notation_md, render_readme_md, render_roadmap_md

Invariants:
  - Uses `yaml.safe_load` when rendering `docs/notation.yaml`.
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

from lib.enums import StepStatus
from lib.roadmap_build.metrics import mode_badge, render_progress_bar, status_badge

PAGES_BOOK_URL = "https://ethanex8.github.io/apex/"


def render_notation_md(notation_path: Path) -> str:
    """Compile `docs/notation.yaml` into reader-facing `book/notation.md`."""
    raw = yaml.safe_load(notation_path.read_text(encoding="utf-8")) or {}
    title = str(raw.get("title") or "Book Notation and Terminology")
    intro = str(raw.get("intro") or "Canonical symbols and terminology used across all chapters.")
    lines = [f"# {title}", "", intro, "", "## Canonical Symbols", ""]
    lines.extend(["| Math Form | Code Form | Meaning | Introduced In |", "| :--- | :--- | :--- | :---: |"])
    for entry in raw.get("symbols") or []:
        sym = f"${entry['symbol']}$" if entry.get("symbol") else "—"
        code = f"`{entry['code_form']}`" if entry.get("code_form") else "—"
        meaning = str(entry.get("meaning") or "").replace("|", "\\|")
        intro_ch = str(entry.get("introduced_in") or "—")
        lines.append(f"| {sym} | {code} | {meaning} | `{intro_ch}` |")
    terms = [str(t) for t in (raw.get("prose_terms") or [])]
    lines.extend(["", "## Plain-English Technical Terms", ""])
    lines.append(
        "The acronyms and proper nouns below appear in plain text without code backticks "
        f"({len(terms)} registered terms in [`docs/notation.yaml`](../docs/notation.yaml))."
    )
    return "\n".join(lines).rstrip() + "\n"


def _render_roadmap_overview(data: dict, metrics: dict) -> list[str]:
    """Render header summary, summary table, dependency DAG, and procurement sections."""
    repo = data["repository"]
    lines: list[str] = [
        "# Apex Engineering Roadmap",
        "",
        (
            f"Generated from [`roadmap.yaml`](./roadmap.yaml). Tracks **{len(metrics['sys_metrics'])} integrated subsystems** "
            f"and **{metrics['total_steps']} engineering milestones** "
            f"(**{metrics['total_couch']} design & simulation** `{metrics['pct_couch']:.0f}%` / **{metrics['total_bench']} bench sessions**) "
            f"for a unified hardware platform ({repo['robot_class']})."
        ),
        "",
        "---",
        "",
        "## Overall Progress",
        "",
        (
            f"- **Total Completion**: `{render_progress_bar(metrics['pct_total'], 16)}` "
            f"**{metrics['total_approved']} / {metrics['total_steps']} steps** (`{metrics['pct_total']:.1f}%`)"
        ),
        (
            f"- **Design & Simulation**: **{metrics['total_couch_done']} / {metrics['total_couch']}** · "
            f"**Hardware Bench Sessions**: **{metrics['total_bench_done']} / {metrics['total_bench']}**"
        ),
    ]
    if metrics["active_step"]:
        st = metrics["active_step"]
        lines.append(
            f"- **Active Step**: **`{st['id']}`** ({mode_badge(st['mode'])}, {status_badge(st['status'])}) — {st['title']}"
        )
    lines.extend(["", "| # | Subsystem | Role | Progress | Design / Bench | Est. Timeline | Workspace |"])
    lines.append("| :---: | :--- | :--- | :--- | :---: | :---: | :--- |")
    for sm in metrics["sys_metrics"]:
        sys_obj = sm["system"]
        slug = re.sub(r"[^a-z0-9-]+", "", sys_obj["name"].lower().replace(" ", "-"))
        bar = render_progress_bar(sm["pct"], 10)
        lines.append(
            f"| **{sys_obj['order']}** | [`{sys_obj['id']}`](#{sys_obj['order']}-{sys_obj['id']}--{slug}) "
            f"— {sys_obj['name']} | {sys_obj['role']} | "
            f"`{bar}` {sm['approved']}/{sm['total']} (`{sm['pct']:.0f}%`) | "
            f"{sm['couch']} / {sm['bench']} | {sys_obj['est_weeks']} | [{sys_obj['workspace']}]({sys_obj['workspace']}) |"
        )
    lines.extend(["", "---", "", "## System Dependency Graph", "", "```mermaid", "flowchart LR"])
    for sm in metrics["sys_metrics"]:
        sys_obj = sm["system"]
        sid = sys_obj["id"]
        lines.append(f'    {sid}["{sys_obj["order"]}. {sid}<br/>{sm["approved"]}/{sm["total"]} steps"]')
    for sm in metrics["sys_metrics"]:
        sid = sm["system"]["id"]
        for dep in sm["system"].get("depends_on") or []:
            lines.append(f"    {dep} --> {sid}")
    lines.extend(["```", "", "---", "", "## Safety Guardrails & Phased Procurement", ""])
    for sg in data["safety_guardrails"]:
        lines.append(f"- **{sg['name']}**: {sg['description']}")
    lines.extend(["", "| Stage | Est. Cost | Components & Equipment |", "| :--- | :---: | :--- |"])
    for item in data["phased_procurement"]:
        lines.append(f"| **{item['stage']}** | **{item['est_cost_usd']}** | {item['items']} |")
    return lines


def _render_system_section(sm: dict) -> list[str]:
    """Render one system's phase progress table and collapsible step checklists."""
    sys_obj = sm["system"]
    sid = sys_obj["id"]
    deps = ", ".join(f"`{d}`" for d in sys_obj.get("depends_on") or []) or "None (Entry Subsystem)"
    lines = [
        f"### {sys_obj['order']}. `{sid}` — {sys_obj['name']}",
        "",
        f"- **Role**: {sys_obj['role']}",
        f"- **Workspace**: [`{sys_obj['workspace']}`]({sys_obj['workspace']})",
        f"- **Builds On**: {deps}",
        f"- **Integration Milestone**: {sys_obj['graduation_demo']}",
        (
            f"- **Progress**: `{render_progress_bar(sm['pct'], 12)}` **{sm['approved']} / {sm['total']}** "
            f"(`{sm['couch']}` design / `{sm['bench']}` bench)"
        ),
        "",
        "| Phase | Steps Done | Design / Bench | Progress |",
        "| :--- | :---: | :---: | :--- |",
    ]
    for ph in sm["phases"]:
        lines.append(
            f"| **{ph['name']}** | {ph['done']} / {ph['total']} | {ph['couch']} / {ph['bench']} | "
            f"`{render_progress_bar(ph['pct'], 10)}` `{ph['pct']:.0f}%` |"
        )
    lines.extend(
        [
            "",
            "<details>",
            f"<summary><strong>View All {sm['total']} Steps for <code>{sid}</code></strong></summary>",
            "",
        ]
    )
    for ph in sm["phases"]:
        lines.extend([f"#### {ph['name']}", ""])
        for st in ph["steps"]:
            chk = "x" if st["status"] == StepStatus.APPROVED else " "
            meta_bits = [mode_badge(st["mode"]), status_badge(st["status"])]
            if st.get("approved_date"):
                meta_bits.append(f"approved `{st['approved_date']}`")
            if st.get("pr_url"):
                meta_bits.append(f"[PR]({st['pr_url']})")
            lines.append(f"- [{chk}] **`{st['id']}`** — **{st['title']}** *({' · '.join(meta_bits)})*")
            lines.append(f"  - **Deliverables**: {'; '.join(f'`{d}`' for d in st['deliverables'])}")
            lines.append(f"  - **Verify**: `{st['verification']}`")
            lines.append(f"  - **First Principles**: {st['first_principles']} *({st['reference_reading']})*")
        lines.append("")
    lines.extend(["</details>", ""])
    return lines


def render_roadmap_md(data: dict, metrics: dict) -> str:
    """Compile full `ROADMAP.md` Markdown text from validated `roadmap.yaml` and `metrics`."""
    lines = _render_roadmap_overview(data, metrics)
    lines.extend(["", "---", "", "## System-by-System Execution Plan", ""])
    for sm in metrics["sys_metrics"]:
        lines.extend(_render_system_section(sm))
    return "\n".join(lines).rstrip() + "\n"


def _render_readme_guide(total_steps: int, book_parts: int, book_chapters: int) -> list[str]:
    """Return the Repository Guide and Engineering Methodology sections for `README.md`."""
    return [
        "",
        "---",
        "",
        "## Repository Guide",
        "",
        f"- [**`Apex Engineering Companion`**]({PAGES_BOOK_URL}) — {book_parts}-part, {book_chapters}-chapter VitePress companion ([`book/`](./book/index.md)) pairing canonical textbook reading maps with synchronized source excerpts, real-hardware tradeoffs, and interactive schematics.",
        "- [**`VISION.md`**](./VISION.md) — Dual-processor architecture, electrical and protocol interface contracts, safety limits, and bill of materials.",
        "- [**`docs/DEVELOPMENT.md`**](./docs/DEVELOPMENT.md) — Local environment setup, simulator provisioning, CI gate commands, and generated-doc workflow.",
        "- [**`docs/REVIEW_PROCESS.md`**](./docs/REVIEW_PROCESS.md) — 3-tier PR review protocol, anti-cheating calibration gates, and workflow flowchart.",
        "- [**`GEMINI.md`**](./GEMINI.md) & [**`docs/STYLE_DECISIONS.md`**](./docs/STYLE_DECISIONS.md) — Platform invariants, [`CHAPTER_TEMPLATE.md`](./docs/CHAPTER_TEMPLATE.md), and [`notation.yaml`](./docs/notation.yaml).",
        "- [**`docs/CHAPTER_INDEX.md`**](./docs/CHAPTER_INDEX.md) & [**`docs/BOOK_LEDGER.md`**](./docs/BOOK_LEDGER.md) — Auto-generated chapter structure, defined symbols, and cross-reference map.",
        f"- [**`ROADMAP.md`**](./ROADMAP.md) — Phase breakdowns, procurement schedule, and all {total_steps} step checklists.",
        "- [**`roadmap.yaml`**](./roadmap.yaml) — Declarative manifest of subsystems, milestones, companion outline, and verification state.",
        "- [**`systems/`**](./systems/brain/README.md) — Subsystem workspaces (`brain`, `drive`, `power`, `limb`, `walker`, `sight`), including [`systems/brain/pcb/BOM.md`](./systems/brain/pcb/BOM.md).",
        "- [**`scripts/`**](./scripts/README.md) — Index of all roadmap, doc-sync, static/visual check, and PR review scripts.",
        "",
        "---",
        "",
        "## Engineering Methodology",
        "",
        "1. **Incremental Specification & Simulation**: Each design milestone implements a bounded module verified in `Verilator` digital simulation, `Yosys`/`nextpnr` FPGA synthesis, KiCad electrical/layout checks (`ERC`/`DRC`), transmission-line solvers, `MuJoCo` rigid-body dynamics, or `pytest`.",
        "2. **Engineering Companion Documentation**: Design milestones pair verified source code and hardware descriptions with focused companion chapters in `systems/<system>/chapters/`, delegating 101 theory to canonical reading lists and linking live code anchors directly to real-hardware tradeoffs.",
        "3. **Staged Hardware Bring-Up**: Subsystems pass automated simulation and board-level verification gates before physical assembly, current-limited power-on testing, and system integration.",
    ]


def render_readme_md(data: dict, metrics: dict) -> str:
    """Compile top-level `README.md` dashboard pointing to GitHub Pages companion and tooling."""
    repo = data["repository"]
    lines: list[str] = [
        f"# {repo['title']}",
        "",
        repo["tagline"],
        "",
        f"- **Target Platform**: {repo['robot_class']}",
        f"- **Estimated BOM**: {repo['estimated_total_bom_usd']}",
        (
            f"- **Scope**: **{metrics['total_couch']} / {metrics['total_steps']} design & simulation steps (`{metrics['pct_couch']:.0f}%`)** "
            f"paired with **{metrics['total_bench']} hardware assembly and laboratory bring-up sessions**."
        ),
        "",
        "---",
        "",
        "## Active Milestone",
        "",
    ]
    if metrics["active_step"]:
        st = metrics["active_step"]
        lines.extend(
            [
                f"**Current Focus**: **`{st['id']}`** ({mode_badge(st['mode'])} · {status_badge(st['status'])}) — **{st['title']}**",
                "",
                f"- **First Principles**: {st['first_principles']}",
                f"- **Verification Gate**: `{st['verification']}`",
            ]
        )
    else:
        lines.append(f"All {metrics['total_steps']} steps completed!")
    lines.extend(
        [
            "",
            "```bash",
            "uv run --with pyyaml python3 scripts/step.py status   # Progress across all 6 subsystems",
            "uv run --with pyyaml python3 scripts/step.py next     # Inspect next pending step & verification gate",
            "python3 scripts/check_code.py                         # Run AST, Ruff, mypy, ShellCheck, C/H & Verilator gates",
            "uv run --with pyyaml python3 scripts/build.py --check # Validate roadmap invariants, book sync & doc consistency",
            "```",
            "",
            "---",
            "",
            "## Subsystems",
            "",
            "| # | Subsystem | Scope | Progress | Design / Bench | Timeline |",
            "| :---: | :--- | :--- | :---: | :---: | :---: |",
        ]
    )
    for sm in metrics["sys_metrics"]:
        sys_obj = sm["system"]
        bar = render_progress_bar(sm["pct"], 8)
        lines.append(
            f"| **{sys_obj['order']}** | [**`{sys_obj['id']}`**]({sys_obj['workspace']}) | "
            f"{sys_obj['name']} | `{bar}` **{sm['approved']} / {sm['total']}** | "
            f"{sm['couch']} / {sm['bench']} | {sys_obj['est_weeks']} |"
        )
    lines.extend(
        _render_readme_guide(metrics["total_steps"], metrics["book_parts"], metrics["book_chapters"])
    )
    return "\n".join(lines).rstrip() + "\n"
