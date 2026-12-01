---
name: technical-writing-author
description: Author and revise clear, first-principles technical documentation, design guides, RFCs, and engineering textbook chapters using a 4-pass pipeline (Layering Blueprint, Mechanism-First Draft, Clean-Room Audit, and Visual/Build Verification). Applies across any repository; defer to project-specific authoring skills when present.
file_names:
    - references/rubric_cold_reader.md
    - references/rubric_math_editor.md
    - references/rubric_macro_critic.md
    - references/rubric_visual_critic.md
    - references/rubric_diff_guardian.md
    - references/rubric_pack_digital_hw.md
---
# Multi-Pass Technical Writing & Textbook Authoring Skill

Use this skill whenever drafting or revising engineering textbook chapters, architecture guides, design specs, or reference documentation.

## Core Philosophy

Write **publication-grade, reader-respecting prose** (*Feynman Lectures*, *The Art of Electronics*, *Harris & Harris*, *Crafting Interpreters*, *OSTEP*) alongside working, verified code.

- **Guiding North Star (Rule of Four)**: Treat **Words** (causal mechanism), **Visuals** (spatial structure), **Numbers** (concrete grounding/boundaries), and **Algebra** (concise general rules) as four equal representations—pick whichever mode(s) maximize clarity per unit complexity.
- **Universal First-Principles Reader**: Write for anyone with **general programming (`if`/`else`, loops, arrays, structs, byte buffers) and foundational STEM literacy** (algebra, intro calculus, linear algebra, physics)—zero assumed domain specialization, niche software internals, or instant theorem recall.
- **Single-Source Contracts**: When present in the repo, follow `docs/CHAPTER_TEMPLATE.md` (structure), `docs/STYLE_DECISIONS.md` (`SD-01`–`SD-06`), `docs/notation.yaml` (symbols), `docs/BOOK_LEDGER.md` (cross-chapter continuity), and `scripts/check_book.py` (enforced lint rules).

---

## Mandatory 4-Pass Authoring Pipeline

### Pass 1: Pedagogical Blueprint & Strict Layering
1. **Source & Syllabus Inventory**: Inventory every constant, interface, normal path, error path, and prior-chapter symbol in `docs/BOOK_LEDGER.md` + `roadmap.yaml` before drafting to prevent duplication and drift.
2. **Template & Scope Budget (`SD-01`, `SD-02`)**: Plan the chapter against `docs/CHAPTER_TEMPLATE.md` (`<= 7,000` prose words soft target, `<= 3` multi-step formal proofs; push large reference catalogs and extra derivations into linked appendices).
3. **Layering & Abstraction Boundaries**: Order stateless primitives before coupled mechanisms, back-link prior chapters cleanly, complete base standards before custom extensions, co-locate helpers with consumers, and separate distinct layers into focused `###` subsections.
4. **Visual & Code Plan (`SD-05`)**: Place an early advance-organizer diagram for multi-part subsystems, pair spatial `<svg>`/Mermaid figures contiguously with concepts, precede every widget with a `:` lead-in sentence, and keep `<<<` slices `<= 25` lines.

### Pass 2: First-Principles Engineering Drafting
1. **Feynman Mechanics & Register (`SD-02`)**: Open directly with physical/algorithmic intuition; follow invariant -> concrete example -> verified code/test, refreshing non-obvious math or physics in 1–2 sentences immediately before use.
2. **Semantic Line Breaks (`SD-04`)**: Write one sentence per Markdown line (no `<br>`) with natural connective tissue, avoiding stock openers (*"N rules govern..."*, *"Notice..."*) and repetitive filler.
3. **Terminology & Typography**: State what each new term does before placing `(**term**)` adjacent, register canonical symbols in `docs/notation.yaml` (`SD-06`), keep headings concise, reserve backticks for code/paths/tokens, and omit volatile benchmark stats or internal step IDs.
4. **Closure & Recall (`SD-03`)**: End each `##` section with a 1–2 sentence takeaway, close the chapter with `## Key Ideas` (`5–10` bullets) and `## Check Your Understanding` (`3–6` section-linked conceptual questions), and keep mid-chapter drills and `<details>` out.

### Pass 3: Clean-Room Audit & Diff-Regression Convergence
If `scripts/build_review_plan.py` exists, run it and execute **every** emitted task verbatim (note: planner emits `Cold-Reader` and `Math & Logic Editor` on every shard, `Macro Critic` and `Visual Critic` on full/affected sweeps, active domain packs from `roadmap.yaml`, and `Diff Guardian` whenever `--base-ref` is passed).
Otherwise, isolate `research` subagents with the bundled `references/rubric_*.md` files (`rubric_diff_guardian.md` against the pre-edit diff).
- **Convergence Loop**: Fix all P0/P1/P2 findings, rebuild docs/visuals, and re-audit touched scopes (`--changed-since` on Round `r+1`) with fresh clean-room reviewers until zero defects remain.

### Pass 4: Build, Link & Visual Verification Gate
Run all repository doc/book/link checks (`build.py --check`, `sync_book.py --check`, `check_book.py`, site build, and light/dark `check_visuals.py`) and confirm clean passes.