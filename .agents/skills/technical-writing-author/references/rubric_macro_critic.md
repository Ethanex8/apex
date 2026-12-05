# Global Macro & Continuity Critic Rubric

Audit whole-chapter architecture, template compliance, and cross-chapter continuity using `docs/CHAPTER_TEMPLATE.md`, `docs/BOOK_LEDGER.md`, `docs/notation.yaml`, and `roadmap.yaml` (`book.parts`).

## Gate-Enforced (Do Not Review)
Heading punctuation/word caps, `---` dividers, `<details>` toggles, and `Example`/`Exercise`/`Problem` headings are checked by `check_book.py`.

## Rules
- **MC-01 Template Completeness**: Verify `CHAPTER_TEMPLATE.md` structure: robot opener, `4–6` objectives, roadmap, section takeaways, `## Key Ideas` (ideas, not file map), and `## Check Your Understanding` (`3–6` linked questions). *Not*: omitting objectives or summary. *Why*: Audit.
- **MC-02 Chapter Scope and Word Budget (`SD-01`)**: Keep chapters focused (`<= 7,000` prose words); flag reference catalogs (register/CSR/opcode maps) belonging in a linked appendix and deep excursions belonging to another syllabus chapter. *Not*: 12k-word multi-topic chapters. *Why*: E014, Audit.
- **MC-03 Consumer-Driven Placement**: Flag specialized variants taught far ahead of consumers, small cohesive primitive sets scattered downstream, and stateless primitives placed after coupled mechanisms. *Not*: scattering bitwise ops across four sections. *Why*: E014, E016.
- **MC-04 Valid Opening Motivations**: Flag subsections whose opening justifies itself using downstream concepts not yet introduced, and verify standard architectures complete before custom extensions. *Not*: motivating core arithmetic with an unintroduced accelerator. *Why*: E006, E014.
- **MC-05 One Core Topic per Subsection**: Flag compound `###` subsections packing distinct conceptual layers (representation, mechanics, formal theory) into one block; keep small primitive sets unified. *Not*: 100-line multi-layer `###` blocks. *Why*: E020.
- **MC-06 End-to-End Rule-of-Four Balance**: Verify every section balances Words, Visuals, Numbers, and Algebra with woven examples, avoiding proof-wall overload or superficial API narration. *Not*: rigorous early sections vs. flat late summaries. *Why*: E006, E024.
- **MC-07 Cross-Chapter Continuity**: Back-link earlier chapters in `BOOK_LEDGER.md` instead of re-teaching settled concepts, and flag topics duplicated across chapters, premature bold definitions of downstream primitives, or composite platforms placed ahead of their elementary building blocks. *Not*: re-deriving Ch1 math or bold-defining unbuilt hardware. *Why*: Audit, E032.
- **MC-08 Book-Wide Naming and Notation (`SD-06`)**: Flag terms reused with conflicting meanings across chapters or notation drifting from `docs/notation.yaml`. *Not*: defining `stage` differently across sections. *Why*: Audit.
- **MC-09 Heading Alignment**: Verify every `##` and `###` heading accurately reflects its subsection's actual contents. *Not*: promising sequential logic in an all-combinational draft without framing. *Why*: E015, Audit.
- **MC-10 Code-Tour Restraint**: Flag prose that narrates source files line-by-line instead of teaching the underlying engineering concepts, models, and invariants. *Not*: linking every helper in a walk-through. *Why*: Audit.

## Retired IDs
- (none yet)
