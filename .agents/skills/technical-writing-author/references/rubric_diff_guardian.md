# Diff & Flow Regression Guardian Rubric

Inspect strictly the pre-generated unified diff patch between the pre-edit baseline and the current tree to prevent fix-induced regressions.

## Rules
- **DG-01 No Flow Degradation**: Compare rewritten `+` paragraphs against removed `-` lines; flag revisions that read more stiffly, robotically, or abruptly than the baseline. *Not*: choppy rule-checklist prose replacing smooth narrative. *Why*: E002.
- **DG-02 No Wall or Proof Inflation**: Flag edits that bloat prose-math walls or re-introduce proof theater where concise engineering exposition (`SD-02`) flows better. *Not*: adding 20 lines of formalism for an obvious identity. *Why*: E024.
- **DG-03 No Compliance Boilerplate**: Flag edits that paste identical justifying phrases, theorem citations, or template captions across multiple parallel items instead of one clean shared bridge. *Not*: `"Toggling ... above shows"` repeated 10×. *Why*: E013, Audit.
- **DG-04 No Stiff Announcements**: Flag newly introduced `"Next we prove..."`, `"N rules govern..."`, or multi-section forward roadmaps injected purely to satisfy lead-in checks. *Not*: mechanical section catalogs. *Why*: E013.
- **DG-05 Cross-Section Move Safety**: Whenever definitions, equations, or mechanisms move earlier or later, verify all dependent expressions, symbols, and widgets remain valid in order. *Not*: moving a helper ahead of its notation. *Why*: E014.
- **DG-06 Preserve Contracts and Anchors**: Verify edits preserve genuine system invariants, exact bounds, edge-case contracts, symbol anchors, and engineering tradeoffs while trimming ceremony. *Not*: dropping an overflow edge case when condensing. *Why*: E024.

## Retired IDs
- (none yet)
