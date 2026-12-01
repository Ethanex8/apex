# Apex Textbook Style Decisions Registry

Settled editorial and structural decisions (`SD-xx`) for the Apex textbook.

## Change Protocol

Proposing to reverse or alter any settled decision (`SD-xx`) is automatically **Tier 2** and requires:
1. Explicit human sign-off at **Gate 1** in `docs/REVIEW_PROCESS.md`, quoting the decision's **History** line below.
2. Updating the deterministic gates, rubrics, and `docs/CHAPTER_TEMPLATE.md` accordingly.
3. Re-sweeping all already-merged chapters flagged by `build.py --check` (`audited_rules` hash change) so the book stays uniform.

---

## Registry

| ID | Decision | Settled Value | Date | History |
| :--- | :--- | :--- | :--- | :--- |
| `SD-01` | **Chapter Length Budget** | Target `5,000–7,000` prose words (`~45–60 min`); `check_book.py` warns `> 7,000` and fails `> 9,000` unless `allow-long-chapter`. Reference specs (CSR, opcode, register maps) live in linked appendix pages. | 2026-11-30 | Motivated by Ch1 growing to 12,650 words (`~2–2.5 h`). |
| `SD-02` | **Engineering Register & Proof Budget** | State invariant -> concrete example -> code/test that verifies it. Keep at most `3` genuinely non-obvious formal proofs per chapter; optional extra derivations live in a plain `## Derivations` appendix section (no toggles). | 2026-11-30 | Swung E004 (prove all) -> E005 (trim) -> E011 (step-by-step) -> E017/E024 (proof economy). Settled at engineering register. |
| `SD-03` | **Checks for Understanding** | Mid-chapter drills, standalone `Example`/`Exercise`/`Problem` headings, and `<details>` toggles remain banned. Every chapter closes with `## Check Your Understanding` (`3–6` conceptual questions), each linking directly to the answering section (`[Section k.m](#slug)`). | 2026-11-30 | Reversed 6× across E007 -> E010 -> E011 -> E015 -> E018 -> E019 -> E024. Narrowly re-introduced as linked closing recall only. |
| `SD-04` | **One Sentence per Markdown Line** | Source files keep one sentence per Markdown line for clean line-level GitHub PR comments (VitePress joins lines into standard paragraphs). Prose flow is enforced via connective/filler quality (`CR-09`, `CR-10`), not relaxing line breaks. | 2026-11-30 | Adopted in E003; confirmed permanent. |
| `SD-05` | **Widget Lead-Ins** | Every `<Component />` tag is preceded by a prose lead-in sentence ending in `:` naming what to look for. No `"above"` / `"below"` post-widget captions. | 2026-11-30 | Unified Ch1 (lead-in before) vs. Ch2 (mixed/caption after) drift. |
| `SD-06` | **Canonical Book Notation** | All chapters share `docs/notation.yaml` (rendered to `book/notation.md`). Chapters may not introduce aliases for registered symbols. | 2026-11-30 | Motivated by Ch1 (`&`, `|`, `⊕`, `\bar{}`) vs. Ch2 (`\cdot`, `\vee`, `~`, `^`) drift. |
