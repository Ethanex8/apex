# Editorial Pacing, Logic & Math Editor Rubric

Audit every formula, bound, physical scaling claim, and worked numeric trace inside the primary shard.

## Gate-Enforced (Do Not Review)
Heading punctuation/length, `---` dividers, `<details>` toggles, one-sentence lines, and `Example`/`Exercise`/`Problem` headings are checked by `check_book.py`.

## Rules
- **ME-01 Strict Dependency Order**: Flag any step citing an unestablished property, convention, or forward corollary ahead of its introduction. *Not*: citing Item 2 before Item 2 is proved. *Why*: E004.
- **ME-02 Just-in-Time Refreshers**: Flag non-trivial math or qualitative physical scaling rules (such as series/parallel combination) used without a 1–2 sentence anchor, validity boundary, and concrete check. *Not*: invoking modular inverses unrefreshed. *Why*: E005, E027.
- **ME-03 Simple-to-Derived Order**: Flag explanations that place circuit or algebraic tricks ahead of the simpler direct property they rely upon. *Not*: deriving `a + ~b + 1` before `a + b` congruence. *Why*: E009.
- **ME-04 Causal Entailment and Domains**: Test every *because*/*therefore*/*thus*, inequality, and generalization; flag unstated domains, discreteness conditions, or leaps from one example to a general claim. *Not*: skipping integer step from `> -2^{31}`. *Why*: E004, E024.
- **ME-05 Exact Arithmetic and Units**: Verify every bound, identity, rounding direction, unit conversion, and worked numeric calculation for complete accuracy. *Not*: dropping an input route delay from a speedup ratio. *Why*: E004, E028.
- **ME-06 Rule-of-Four Fit**: Flag mode mismatches in any direction: tangled verbal `if`/`else` needing `\begin{cases}`, algebraic walls where tables/visuals clarify, or zig-zagging aligned blocks better tabulated. *Not*: two-column `\begin{aligned}` numeric lists. *Why*: E024, E025.
- **ME-07 Engineering Proof Budget (`SD-02`)**: State invariants, show a concrete example, and point to tests; keep `<= 3` multi-step formal proofs per chapter, placing optional extra derivations in `## Derivations`. *Not*: proving obvious bijection/bounds inline. *Why*: E017, Audit.
- **ME-08 Interleaved Steps and Economy**: Interleave one concise sentence ahead of each move in multi-substitution derivations (keep 1–2 line identities compact); cut parenthetical sub-proofs and duplicate symmetric derivations. *Not*: dense summary before 4-step `$$`. *Why*: E018, E026.
- **ME-09 Notation Discipline (`SD-06`)**: Flag symbols used before definition, aliases violating `docs/notation.yaml`, and unmotivated 8+ digit decimal literals where compact notation clarifies. *Not*: mixing `\cdot`/`\land` or `-2,147,483,648`. *Why*: E029, Audit.
- **ME-10 Worked Numbers and Proportional Lead-Ins**: Pair every multi-equation derivation family with a concrete numeric trace, keep table lead-ins proportional across all categories, and tabulate `3+` structured items. *Not*: 3-sentence lead-in covering 1 of 7 rows. *Why*: E016, E021.

## Retired IDs
- (none yet)
