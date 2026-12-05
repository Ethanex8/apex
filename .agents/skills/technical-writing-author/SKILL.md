---
name: technical-writing-author
description: Author and revise clear, high-signal engineering companion chapters, design guides, RFCs, and hardware documentation using a 4-pass pipeline (Blueprint & Reading-Map Gate, Engineering Companion Draft, Lean Clean-Room Audit, and Visual/Build Verification). Applies across any repository; defer to project-specific authoring skills when present.
file_names:
    - references/rubric_companion_editor.md
    - references/rubric_visual_critic.md
    - references/rubric_diff_guardian.md
    - references/rubric_pack_digital_hw.md
---
# Multi-Pass Engineering Companion & Technical Writing Skill

Use this skill whenever drafting or revising engineering companion chapters, architecture guides, design specs, or reference documentation.

## Core Philosophy

Write **high-signal, practitioner-grade engineering monographs** (in the spirit of *MIT Lab Notes*, *The Art of Electronics*, and *Fabien Sanglard*) paired with working, verified code and hardware.

- **Delegate 101 Theory, Own Real Engineering**: Point readers to canonical textbooks (`::: tip Prerequisites & Canonical Reading` and `book/reading-list.md`) for standard 101 prerequisites; invest prose strictly in project architecture, specific-part constraints, design tradeoffs, verified code, and bench measurements.
- **Guiding North Star (Rule of Four)**: Treat **Words** (causal mechanism and tradeoffs), **Visuals** (spatial structure), **Numbers** (concrete sizing and boundaries), and **Algebra** (project-critical bounds) as four equal representations—pick whichever maximizes clarity per unit complexity.
- **Single-Source Contracts**: When present in the repo, follow `docs/CHAPTER_TEMPLATE.md` (structure), `docs/STYLE_DECISIONS.md` (`SD-01`–`SD-06`), `docs/notation.yaml` (symbols), `docs/BOOK_LEDGER.md` (cross-chapter continuity), and `scripts/check_book.py` (enforced lint rules).

---

## Mandatory 4-Pass Authoring Pipeline

### Pass 1: Blueprint & Reading-Map Gate
1. **Inventory & Delegation Split**: Audit `docs/BOOK_LEDGER.md`, `roadmap.yaml`, and target code/hardware; explicitly separate **delegated 101 prerequisites** (exact canonical textbook chapters/sections) from **unique project design & hardware mechanics**.
2. **Scope & Visual Blueprint (`SD-01`, `SD-05`)**: Plan sections (`2,000–5,000` prose words; large catalogs in linked appendices) and assign one focused `<svg>` Vue widget per non-obvious interactive mechanism—never Mermaid box circuit schematics or cross-subsection mega-widgets.
3. **Human Outline Checkpoint**: Pause for a brief human blueprint check whenever launching a brand-new chapter or major structural reorganization before drafting prose or widgets.

### Pass 2: Engineering Companion Drafting
1. **Engineering Register (`SD-02`)**: Open directly with the hardware/software problem, concrete constraints, and `::: tip Prerequisites & Canonical Reading`; follow invariant -> concrete tradeoff/numbers -> live-synced `<<<` slice (`<= 25` lines) or verification check.
2. **Semantic Line Breaks (`SD-04`)**: Write one sentence per Markdown line (no `<br>`) with crisp transitions, avoiding textbook-101 filler, negative-foil openings, volatile run metrics, and internal step IDs.
3. **Terminology & Typography (`SD-06`)**: Define project-specific interfaces/signals clearly before use, register shared symbols in `docs/notation.yaml`, keep headings concise, and reserve backticks for code/paths/tokens.
4. **Closure (`SD-03`)**: End each `##` section with a 1–2 sentence takeaway and close the chapter with concise `## Key Ideas` (`3–8` engineering invariants; `## Check Your Understanding` is optional, mid-chapter drills and `<details>` stay out).

### Pass 3: Lean Clean-Room Audit & Diff-Regression Convergence
If `scripts/build_review_plan.py` exists, run it and execute **every** emitted task verbatim against `references/rubric_*.md` (`Companion Editor`, `Visual & Schematic Critic` with Mermaid + widget manifest, active domain pack, and `Diff Guardian` when `--base-ref` is passed).
Otherwise, isolate `research` subagents with the bundled `references/rubric_*.md` files.
- **Convergence Loop**: Fix all P0/P1/P2 findings, rebuild docs/visuals, and re-audit touched scopes (`--changed-since` on Round `r+1`) with fresh clean-room reviewers until zero defects remain.

### Pass 4: Build, Link & Visual Verification Gate
Run all repository doc/book/link checks (`build.py --check`, `sync_book.py --check`, `check_book.py`, site build, and light/dark `check_visuals.py`) and confirm clean passes.