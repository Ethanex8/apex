# Digital Hardware & FPGA Domain Pack

Loaded only for chapters tagged `digital_hw` in `roadmap.yaml` (`review_packs`). Apply alongside the core rubrics.

## Rules
- **PK-01 End-to-End Datapath Completeness**: Flag multi-stage datapath prose or diagrams omitting boundary initialization/extraction, intermediate stages, output assembly, or quantitative latency comparison against the alternative architecture. *Not*: showing an isolated carry slice without init/exit or switch-matrix comparison. *Why*: E028.
- **PK-02 Real-Part FPGA Resource Mapping**: Map hardware designs explicitly onto real target-device primitives (Gowin GW2A `LUT4`, `CLS0–CLS2` carry spine, `Reg0`/`Reg1`, `RAM16SDP4`, `BSRAM`, `18x18` DSP, switch matrix) rather than generic floating boxes. *Not*: generic unmapped adder or register blocks. *Why*: E028, E032.
- **PK-03 Standard Schematic Symbols (Zero Mermaid Circuits)**: Render transistors, logic gates, and muxes with recognized MOSFET or IEEE/ANSI `<svg>` symbols (`MosfetSymbol`, `LogicGateSymbol`), never Mermaid box flowcharts or opaque unlabeled boxes. *Not*: Mermaid `Top NOR` boxes or plain rectangles for gates. *Why*: E029, E032, E033.
- **PK-04 Explicit Bit-Field Labeling**: Require explicit `Bits hi..lo` labels across prose, tables, and bit-slice diagrams instead of cryptic datasheet bracket shorthand. *Not*: `imm[12|10:5]`. *Why*: E002.
- **PK-05 Compact Bounds & Interleaved HDL**: Prefer compact exponential bounds ($2^{31}-1$) over 8+ digit decimal literals, explicitly note fixed-width vs. host precision differences, and keep concise idiomatic SystemVerilog paired directly with the hardware block it synthesizes. *Not*: `-2,147,483,649` or disconnected syntax dumps. *Why*: E029, E032.

## Retired IDs
- **PK-06** (merged into `PK-05`, E033)
