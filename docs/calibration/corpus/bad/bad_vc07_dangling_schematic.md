---
id: bad_vc07_dangling_schematic
rubric: visual_critic
expect: [VC-07]
source: E032
---
### Configurable Logic Tile Anatomy

The tile header summarizes `2 LUT4 + 2 Reg + Carry` and lists output terminals `F0 / Q0` and `F1 / Q1` on the right output bus.
Inside the zoomed schematic below, `LUT4_0` connects through `Reg0` and a bypass multiplexer to `F0 / Q0`, while `LUT4_1` connects only to the 5-input merge multiplexer and leaves `Reg1`, the second bypass multiplexer, and the wire driving `F1 / Q1` omitted.
