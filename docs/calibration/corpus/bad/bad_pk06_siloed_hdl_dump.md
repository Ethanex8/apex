---
id: bad_pk06_siloed_hdl_dump
rubric: pack_digital_hw
expect: [PK-06]
source: E032
---
### Combinational Gates and Multiplexers

A NOT gate inverts one input, a NAND gate drives low only when both inputs are high, and a 2-to-1 multiplexer selects `a` or `b` from `sel` without showing any SystemVerilog code alongside those primitives.

### Flip-Flops and Memory Arrays

A D flip-flop samples `D` on `posedge clk` and a memory array indexes words by address, again leaving all HDL syntax out of the section.

### SystemVerilog Syntax Overview

Here we finally introduce `assign`, `always_comb`, `always_ff`, `<=`, and unpacked memory arrays all together in one reference block.
