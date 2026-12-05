# Visual Pedagogy & Surface Critic Rubric

Audit `<svg>` diagrams, Mermaid flowcharts, interactive widgets, CSS, and desktop/mobile light/dark screenshots.

## Gate-Enforced (Do Not Review)
Double `---` dividers above `##`, static SVG `font-size < 9.5`, and Mermaid `LR` edge/semicolon syntax are checked by `check_book.py` and `check_visuals.py`.

## Rules
- **VC-01 SVG-First Substance and Single Title**: Flag widgets rendering text/equation cards instead of genuine spatial/schematic `<svg>` diagrams, and flag duplicate stacked titles or filler badges. *Not*: `"Intuition Builder"` badge beside title. *Why*: E015, E017.
- **VC-02 Widget Lead-In and Contiguity (`SD-05`)**: Require a prose lead-in ending in `:` before every widget with zero premature symbols, placed beside its concept without *"above"*/*"below"* captions. *Not*: widget first, `"Toggling above shows"` after. *Why*: E021, Audit.
- **VC-03 Math and Typography Hygiene**: Inspect screenshots and CSS for clipped/scrolling inline math, sawtooth/clipped aligned equations on desktop or mobile, and serif overrides leaking into `.hw-widget`. *Not*: `overflow-x: auto` on inline math. *Why*: E005, E025.
- **VC-04 SVG Legibility and Contrast**: Verify light/dark desktop and mobile renders show crisp viewBox scaling, readable text (`>= 9.5`), aligned wires, zero overlap, high contrast, and unclipped Mermaid nodes. *Not*: 7 px wire gaps or clipped `<foreignObject>`. *Why*: E001, E030.
- **VC-05 Per-Subsection Visual Ownership**: Flag combined visuals covering earlier visual-less subsections, and flag subsections explaining spatial layouts or multi-stage mechanisms purely verbally without an owned diagram (skip pure API/algebra). *Not*: burying one late overview. *Why*: E027, E028.
- **VC-06 No Redundant Visuals**: Flag widgets or diagrams that merely restate an adjacent Markdown table or duplicate another widget in the same chapter without adding spatial or interactive insight. *Not*: two ring-adder widgets doing the same job. *Why*: Audit.
- **VC-07 Shared Legend, True Edges, and Complete Schematics**: Verify chapter diagrams share one semantic signal-color legend, draw genuine dataflow edges, and visibly render and wire every sub-block, symmetric lane, and port named in the header or prose. *Not*: claiming `2 Reg` or `F1/Q1` while omitting `Reg1`. *Why*: E030, E032.
- **VC-08 Mobile Key-Result Visibility**: Verify interactive widgets keep their primary computed summary visible in the initial mobile viewport. *Not*: pushing results off-screen below controls. *Why*: E030.
- **VC-09 Explicit State Transitions**: When illustrating stateful or sequential mechanisms, verify diagrams clearly contrast initial pre-transition state against post-transition state. *Not*: showing only post-transition values. *Why*: E030.

## Retired IDs
- (none yet)
