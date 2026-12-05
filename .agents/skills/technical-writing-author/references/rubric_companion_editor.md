# Engineering Companion Editor Rubric

Audit chapter clarity, technical rigor, scope discipline, and cross-chapter continuity using `docs/CHAPTER_TEMPLATE.md`, `docs/STYLE_DECISIONS.md`, `docs/BOOK_LEDGER.md`, `docs/notation.yaml`, and `docs/CHAPTER_INDEX.md`.

## Gate-Enforced (Do Not Review)
Heading punctuation/word caps, non-code backticks, bold word caps, one-sentence lines, `40`-word sentence cap, `---` dividers, `<details>`, and `Example`/`Exercise`/`Problem` headings are checked by `check_book.py`.

## Rules
- **CE-01 Prerequisite Links & Project Self-Containment**: Verify `::: tip Prerequisites & Canonical Reading` covers assumed 101 theory, while every Apex-specific signal, register, module, or contract is defined before use without bare *"above"*/*"below"* pointers. *Not*: using a custom register or signal before defining it. *Why*: E002, E033.
- **CE-02 No Generic 101 Re-Teaching (`SD-01`)**: Flag extended generic textbook-101 tutorials or freshman derivations (basic gates, latches, binary 101, textbook parsing) that belong in `Prerequisites & Canonical Reading` instead of companion prose, and flag reference catalogs belonging in appendices. *Not*: 120-line binary/modular-ring 101 ahead of an ISA oracle. *Why*: E033.
- **CE-03 Template & Scope Alignment**: Verify `CHAPTER_TEMPLATE.md` completeness (robot opener, `Prerequisites & Canonical Reading`, section takeaways, `## Key Ideas` with real invariants not file maps) and confirm every heading matches its section contents. *Not*: omitting takeaways or promising unauthored hardware. *Why*: E015, E031, E033.
- **CE-04 Engineering Register & Honest Tradeoffs (`SD-02`)**: State concrete invariants, real-hardware tradeoffs, and failure modes directly; flag proof theater, hand-waved design claims, or verification assertions exceeding what the code or test actually checks. *Not*: claiming full equivalence when CSR state is unchecked. *Why*: E024, E027, E033.
- **CE-05 Exact Math, Bounds, and Units**: Verify every equation, timing/sizing inequality, bit-width bound, rounding rule, unit conversion, and worked numeric trace for complete accuracy and valid domains. *Not*: dropping routing delay from a speedup ratio or confusing floor vs. truncating division. *Why*: E004, E024, E028.
- **CE-06 Rule-of-Four & Notation Discipline (`SD-06`)**: Flag mode mismatches (tangled verbal conditionals needing `\begin{cases}`, zig-zagging aligned lists better tabulated, `3+` structured items trapped in prose) and symbols drifting from `docs/notation.yaml`. *Not*: two-column aligned numeric lists or `\cdot`/`\land` drift. *Why*: E025, E029.
- **CE-07 Actor, Phase, and Code Faithfulness**: Name the exact actor/phase (build-time toolchain vs. runtime hardware/firmware) instead of umbrella *"software"*, motivate host-vs.-hardware workarounds, and verify prose matches transcluded `<<<` code slices without line-by-line narration. *Not*: "software adds bias automatically" or narrating every helper line. *Why*: E022, E026, E031.
- **CE-08 Complete Edge-Case Coverage**: When an Apex mechanism branches on a condition or boundary (alignment fault, divide-by-zero, overflow, simultaneous push+pop), verify exact operation order and concrete boundary values across every path. *Not*: tracing only the happy path while skipping fault priority. *Why*: E022, E023.
- **CE-09 Calm Flow & Clean Prose**: Open sections directly with the engineering goal (no negative-foil openings or cold edge failures), keep table lead-ins proportional, and cut stock filler (*"N rules govern..."*, *"Notice..."*, repetitive *"cleanly"*, detached `— (**Acronym**)`). *Not*: "Unlike X, Y is not...". *Why*: E016, E020, E029.
- **CE-10 Cross-Chapter Continuity & Zero Volatile Stats**: Back-link prior chapters and appendices in `BOOK_LEDGER.md` instead of repeating settled material, and flag volatile test timings, slice counts, or internal step IDs (`brain-03`) in prose. *Not*: repeating Appendix A FPGA specs or citing "0.12 s on 33 slices". *Why*: E031, E033.

## Retired IDs
- (none yet)
