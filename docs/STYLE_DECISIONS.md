# Apex Companion Style Decisions Registry

Settled editorial and structural decisions (`SD-xx`) for the Apex Engineering Companion.

## Change Protocol

Proposing to reverse or alter any settled decision (`SD-xx`) is automatically **Tier 2** and requires:
1. Explicit human sign-off at **Gate 1** in `docs/REVIEW_PROCESS.md`, quoting the decision's **History** line below.
2. Updating the deterministic gates, rubrics, and `docs/CHAPTER_TEMPLATE.md` accordingly.
3. Re-sweeping all already-merged chapters flagged by `build.py --check` (`audited_rules` hash change) so the companion stays uniform.

---

## Registry

| ID | Decision | Settled Value | Date | History |
| :--- | :--- | :--- | :--- | :--- |
| `SD-01` | **Companion Scope & Length Budget** | Target `2,000–5,000` prose words focused strictly on Apex architecture, real-part tradeoffs, verified code, and bench labs; `check_book.py` warns `> 6,000` and fails `> 8,000` unless `allow-long-chapter`. Delegate standard 101 theory to `::: tip Prerequisites & Canonical Reading` and [`book/reading-list.md`](../book/reading-list.md); place reference specs in linked appendices. | 2026-12-05 | Pivoted from standalone 5k–7k textbook model (2026-11-30) to Engineering Companion + Canonical Reading Map to eliminate generic 101 re-teaching and compression flaws. |
| `SD-02` | **Engineering Register** | State invariant -> concrete hardware/software tradeoff -> verified code, test, or bench measurement. Omit textbook-101 proof theater; derive math inline only for novel or project-critical bounds (such as Bresenham error or Q15 saturation). | 2026-12-05 | Settled from 2026-11-30 engineering register; retired `## Derivations` proof walls during Companion pivot. |
| `SD-03` | **Closing Summary & No Drills** | Mid-chapter drills, standalone `Example`/`Exercise`/`Problem` headings, and `<details>` toggles remain banned. Every chapter closes with concise `## Key Ideas` (`3–8` engineering invariants); `## Check Your Understanding` is optional (must link valid `#section-slug` anchors when present). | 2026-12-05 | Evolved from 2026-11-30 closing recall; made quiz questions optional for engineering companion monographs. |
| `SD-04` | **One Sentence per Markdown Line** | Source files keep one sentence per Markdown line for clean line-level GitHub PR comments (VitePress joins lines into standard paragraphs). Prose flow is enforced via clarity rules (`CE-09`), not relaxing line breaks. | 2026-11-30 | Adopted in E003; confirmed permanent. |
| `SD-05` | **Widget Lead-Ins** | Every `<Component />` tag is preceded by a prose lead-in sentence ending in `:` naming what to observe. No `"above"` / `"below"` post-widget captions. | 2026-11-30 | Unified Ch1 vs. Ch2 lead-in drift. |
| `SD-06` | **Canonical Book Notation** | All chapters share `docs/notation.yaml` (rendered to `book/notation.md`). Chapters may not introduce aliases for registered symbols. | 2026-11-30 | Motivated by Ch1 vs. Ch2 boolean/logic operator drift. |
