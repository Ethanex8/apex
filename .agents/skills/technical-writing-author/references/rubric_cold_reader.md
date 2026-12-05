# Sequential Novice Cold-Reader Rubric

Read strictly top to bottom assuming only general programming (`if`/`else`, loops, arrays, structs, buffers) and foundational STEM literacy; prior chapters in `docs/BOOK_LEDGER.md` count as known.

## Gate-Enforced (Do Not Review)
Heading word/symbol limits, non-code backticks, bold word counts, one-sentence lines, `40`-word cap, `---` dividers, `<details>`, and `Example`/`Exercise`/`Problem` headings are checked by `check_book.py`.

## Rules
- **CR-01 Closed-World Ordering**: Flag undefined terms, symbols, paraphrased identifiers, or bare pointers (*"below"*/*"above"*) ahead of definitions; passing glossary mentions in `BOOK_LEDGER.md` never excuse relying on unbuilt mechanisms. *Not*: using a mechanism already built earlier in `BOOK_LEDGER.md`. *Why*: E002, E025, E029, E032.
- **CR-02 Simple Before Coupled**: Place stateless primitives ahead of coupled mechanisms, and define underlying operations before invoking derived behavior. *Not*: jumping straight into state machines before wire gates. *Why*: E018, E027.
- **CR-03 Intuition Before Formalism**: Establish plain-language mechanics and concrete numbers ahead of formal bounds, set notation, or equations. *Not*: opening a section with $\forall x \in \mathbb{Z}$. *Why*: E020, E021.
- **CR-04 Declared Abstraction Boundary**: Enforce the chapter's opening scope; flag prose leaking lower-layer internals when the boundary restricts to observable contracts. *Not*: noting microarchitecture inside an ISA chapter. *Why*: E007, E015, E025.
- **CR-05 No Specialist Analogies or Constants**: Replace niche software analogies (databases, consensus, kernel paging, runtimes) and project tuning constants inside general theory with everyday STEM explanations. *Not*: "like a write-ahead log". *Why*: E003.
- **CR-06 Actor and Phase Clarity**: Name the exact actor and phase (build-time toolchain vs. runtime hardware) instead of umbrella nouns (*"software"*, *"system"*). *Not*: "software adds the bias automatically". *Why*: E022.
- **CR-07 Motivated Conversions and Rationales**: Before showing a helper conversion or workaround, state what fails for callers on unconverted inputs; justify design choices honestly. *Not*: boasting about avoiding `if`/`else`. *Why*: E007, E026.
- **CR-08 Complete Branch Walkthroughs**: When a mechanism splits at a condition, trace exact operation order and concrete values across every branch without skipping edge paths. *Not*: tracing only the happy branch. *Why*: E022.
- **CR-09 Calm Bridges and Upfront Takeaways**: Open sections directly with the goal and bridge from the prior sibling (never negative foils or cold edge failures); lead comparative tables with the takeaway. *Not*: "Unlike X, Y is not...". *Why*: E020, E029.
- **CR-10 Clean Style and No Stock Filler**: Cut stock openers (*"N rules govern..."*, *"Notice..."*), repetitive *"cleanly"* filler, and detached definitions (`— ... (**Acronym**)` or `3+` stacked acronyms). *Not*: fluent prose transitions. *Why*: E003, E015, Audit.
- **CR-11 Model Fidelity and Honesty**: State simplifying divergences from real systems explicitly; flag proof or verification claims exceeding what the artifact actually checks. *Not*: claiming full equivalence when CSR state is unchecked. *Why*: E027, Audit.
- **CR-12 No Volatile Stats or Internal IDs**: Flag benchmark runtimes, tool slice counts, or internal roadmap step IDs (`brain-03`) in reader prose. *Not*: "passes in 0.12 s on 33 slices". *Why*: Audit.

## Retired IDs
- (none yet)
