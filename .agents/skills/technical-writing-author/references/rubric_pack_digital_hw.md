# Digital Hardware & Silicon Domain Pack

Loaded only for chapters tagged `digital_hw` in `roadmap.yaml` (`review_packs`). Apply alongside the core rubrics.

## Rules
- **PK-01 End-to-End Hardware Architecture**: Flag hierarchical or multi-stage datapath prose/diagrams omitting boundary initialization/extraction, intermediate stages, output assembly, or quantitative latency speedup vs. baseline. *Not*: showing an isolated LUT slice without carry init/exit. *Why*: E028.
- **PK-02 Whole-Platform Hardware Mapping**: Introduce interconnect, memory, clock distribution, and I/O alongside compute cells, and map FPGA datapaths (such as adders or memories) explicitly onto those logic-tile slices and carry/memory resources rather than floating boxes. *Not*: generic unmapped adder blocks. *Why*: E028, E032.
- **PK-03 Standard Symbols and Substrate Depth**: Render elementary primitives (transistors, gates, muxes) with recognized MOSFET or IEEE/ANSI symbols, and open newly introduced stateful or storage cells (latches, flip-flops, SRAM) down to their transistor/gate substrate before abstracting them. *Not*: opaque boxes for latches/SRAM. *Why*: E029, E032.
- **PK-04 Bit-Field Labeling**: Require explicit `Bits hi..lo` labels across prose, tables, and bit-slice diagrams instead of cryptic datasheet bracket shorthand. *Not*: `imm[12|10:5]`. *Why*: E002.
- **PK-05 Compact Power-of-Two Boundaries**: Prefer compact exponential bounds ($2^{31}-1$) over 8+ digit decimal literals in derivations, and state fixed-width vs. host unlimited-precision differences explicitly. *Not*: `-2,147,483,649`. *Why*: E029.
- **PK-06 Interleaved HDL Idioms**: Weave concise idiomatic HDL snippets alongside each newly introduced hardware primitive or building block rather than siloing syntax into one disconnected reference dump. *Not*: teaching gates, adders, and flip-flops with zero HDL before one late syntax section. *Why*: E032.

## Retired IDs
- (none yet)
