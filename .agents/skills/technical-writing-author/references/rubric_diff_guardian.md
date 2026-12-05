# Diff & Flow Regression Guardian Rubric

Inspect strictly the pre-generated unified diff patch between the pre-edit baseline and the current tree to prevent fix-induced regressions.

## Rules
- **DG-01 No Flow Degradation**: Compare rewritten `+` paragraphs against removed `-` lines; flag revisions that read more stiffly, robotically, or abruptly than the baseline. *Not*: choppy rule-checklist prose replacing smooth narrative. *Why*: E002.
- **DG-02 No 101 Bloat or Proof Inflation**: Flag edits that re-introduce generic textbook-101 derivations or proof theater where concise engineering exposition (`SD-02`) and a canonical reading link flow better. *Not*: adding 20 lines of freshman formalism for an obvious identity. *Why*: E024, E033.
- **DG-03 No Compliance Boilerplate**: Flag edits that paste identical justifying phrases, stiff `"Next we prove..."` announcements, or template captions across parallel items instead of clean prose. *Not*: `"Toggling ... above shows"` repeated across widgets. *Why*: E013, E031.
- **DG-04 Cross-Section Move Safety**: Whenever definitions, equations, or mechanisms move earlier or later, verify all dependent expressions, symbols, and widgets remain valid in order. *Not*: moving a helper ahead of its notation. *Why*: E014.
- **DG-05 Preserve Contracts and Anchors**: Verify edits preserve genuine hardware/software invariants, exact bounds, edge-case contracts, symbol anchors, and real-part tradeoffs while trimming ceremony. *Not*: dropping an overflow edge case when condensing. *Why*: E024.

## Retired IDs
- **DG-06** (merged into `DG-03` / renumbered cleanly in E033)
