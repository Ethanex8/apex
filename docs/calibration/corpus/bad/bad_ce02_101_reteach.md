---
id: bad_ce02_101_reteach
rubric: companion_editor
expect: [CE-02]
source: E033
---
# Chapter 2 ALU and Register File

## 1. Binary Numbers and Boolean Logic 101

Computers store numbers in base-2 binary using zeros and ones.
In 4-bit binary, `0000` equals zero, `0001` equals one, `0010` equals two, `0011` equals three, and `1111` equals fifteen.
To convert binary to hexadecimal, group four bits at a time using digits `0` through `9` and letters `A` through `F`.

Next, a truth table lists every possible combination of Boolean inputs.
An AND gate outputs `1` only when both inputs equal `1`.
An OR gate outputs `1` when either input equals `1`.
A NOT gate flips `0` to `1` and `1` to `0`.
By De Morgan's theorem, inverting an AND gate equals ORing the inverted inputs.
A half adder combines an XOR gate and an AND gate to sum two single bits with a carry-out.

(This 101 primer continues for 120 lines before mentioning the project's actual ALU module, FPGA primitives, or SystemVerilog code.)
