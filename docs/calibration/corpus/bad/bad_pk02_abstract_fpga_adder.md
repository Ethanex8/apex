---
id: bad_pk02_abstract_fpga_adder
rubric: pack_digital_hw
expect: [PK-02]
source: E032
---
### FPGA Carry-Chain Adder

An FPGA implements a 4-bit adder across four generic floating rectangles labeled `"Carry Slice 0"` through `"Carry Slice 3"` connected by an abstract carry arrow.
The diagram omits how the bits actually pack into the device's previously introduced multi-LUT configurable logic tiles, carry multiplexers, sum XOR gates, and optional output flip-flops.
