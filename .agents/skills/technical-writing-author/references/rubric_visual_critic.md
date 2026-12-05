# Visual & Schematic Critic Rubric

Audit `<svg>` diagrams, Mermaid blocks, interactive Vue widgets, CSS, and desktop/mobile light/dark screenshots.

## Gate-Enforced (Do Not Review)
Double `---` dividers above `##`, static SVG `font-size < 9.5`, and Mermaid `LR` edge/semicolon syntax are checked by `check_book.py` and `check_visuals.py`.

## Rules
- **VC-01 SVG-First Schematics & Zero Mermaid Circuits**: Flag text-card widgets, duplicate titles/badges, and **any Mermaid flowchart drawing hardware circuits** (transistors, gates, latches, flip-flops, registers, datapaths). Reserve Mermaid strictly for software pipelines or high-level system graphs. *Not*: drawing NOR gates or RAM banks in Mermaid boxes. *Why*: E017, E033.
- **VC-02 Widget Lead-In & Contiguity (`SD-05`)**: Require a prose lead-in ending in `:` before every widget with zero premature symbols, placed beside its concept without *"above"*/*"below"* captions. *Not*: widget first, `"Toggling above shows"` after. *Why*: E021, E031.
- **VC-03 Math & Typography Hygiene**: Inspect screenshots and CSS for clipped/scrolling inline math, sawtooth/clipped aligned equations on desktop or mobile, and serif overrides leaking into `.hw-widget`. *Not*: `overflow-x: auto` on inline math. *Why*: E005, E025.
- **VC-04 SVG Legibility, Alignment & Contrast**: Verify light/dark desktop and mobile renders show crisp viewBox scaling, readable text (`>= 9.5`), aligned wires, zero overlap, high contrast, and unclipped Mermaid nodes. *Not*: 7 px wire gaps or clipped `<foreignObject>`. *Why*: E001, E030.
- **VC-05 Focused Single-Concept Widgets**: Flag cross-subsection multi-tab mega-widgets that starve sibling subsections of a figure or tempt low-fidelity placeholder diagrams; each visual subsection must render its own focused diagram directly. *Not*: hiding Section 2.1's circuit inside Tab 1 of a Section 2.2 widget. *Why*: E027, E033.
- **VC-06 No Redundant or Low-Value Visuals**: Flag diagrams or widgets that merely restate an adjacent Markdown table, duplicate another widget (including a hidden tab), or add generic 101 clutter without interactive or spatial insight. *Not*: Mermaid box diagram duplicating a Vue widget 15 lines later. *Why*: E031, E033.
- **VC-07 Complete Schematics & Mobile Readout**: Verify diagrams share semantic signal tokens, wire every named port/lane, show before/after transitions on stateful visuals, and keep primary results visible in the initial mobile viewport. *Not*: claiming `F1/Q1` while omitting `Reg1` or hiding results off-screen. *Why*: E030, E032.

## Retired IDs
- **VC-08** (merged into `VC-07`, E033)
- **VC-09** (merged into `VC-07`, E033)
