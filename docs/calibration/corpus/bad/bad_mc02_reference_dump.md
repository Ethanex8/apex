---
id: bad_mc02_reference_dump
rubric: companion_editor
expect: [CE-02, CE-03]
source: Audit
---
# Chapter 9 Peripheral Reference

This chapter prints the full register specification for every on-chip controller.

## 1. Complete Register Map

| Address | Register | Bits 31..24 | Bits 23..16 | Bits 15..8 | Bits 7..0 | Reset | Access |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `0x4000_0000` | `CTRL0` | `EN` | `MODE` | `DIV` | `IRQ` | `0x0000_0000` | RW |
| `0x4000_0004` | `STAT0` | `BUSY` | `ERR` | `TXCNT` | `RXCNT` | `0x0000_0000` | RO |
| `0x4000_0008` | `BAUD` | — | — | `HI` | `LO` | `0x0000_01B2` | RW |
| `0x4000_000C` | `TXDATA` | — | — | — | `BYTE` | `0x0000_0000` | WO |
| `0x4000_0010` | `RXDATA` | — | — | — | `BYTE` | `0x0000_0000` | RO |

(Repeated for 24 more register tables with zero conceptual synthesis, no learning objectives, no Key Ideas, and no Check Your Understanding.)
