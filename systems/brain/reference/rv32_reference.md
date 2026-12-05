# Appendix B: RV32IM, Zicsr, Xapex, and MMIO Reference

This lookup appendix consolidates the complete binary encodings, register ABI conventions, memory-mapped device offsets, control register bitfields, and trap priorities implemented by [`oracle.py`](../sim/oracle.py) for [Chapter 1](../chapters/01_isa_and_binary_arithmetic.md) and later hardware chapters.

Toggle individual bit columns in the interactive decoder below to inspect how primary 7-bit opcodes, secondary selectors, and illegal-instruction traps partition all 32-bit machine words:

<RiscvBitfieldDecoder />

## ABI Register Map (`x0`–`x31`)

Standard RISC-V assembly assigns mnemonic names and call preservation rules (**callee-saved** across subroutine calls vs. **caller-saved** scratch storage) to the 32 integer registers:

| Hardware Reg | ABI Name | Software Role | Call Preservation |
| :---: | :---: | :--- | :--- |
| `x0` | `zero` | Hardwired constant zero (writes ignored) | Constant `0` |
| `x1` | `ra` | Return address saved by `jal` / `jalr` | Caller-saved |
| `x2` | `sp` | Stack pointer (initialized near top of BRAM, grows downward) | Callee-saved |
| `x3` | `gp` | Global static-data base pointer | Unallocatable |
| `x4` | `tp` | Thread-local context pointer | Unallocatable |
| `x5`–`x7` | `t0`–`t2` | Scratch temporaries | Caller-saved |
| `x8` | `s0` / `fp` | Saved register or stack frame pointer | Callee-saved |
| `x9` | `s1` | Saved register | Callee-saved |
| `x10`–`x11` | `a0`–`a1` | Function arguments and return values | Caller-saved |
| `x12`–`x17` | `a2`–`a7` | Additional function arguments | Caller-saved |
| `x18`–`x27` | `s2`–`s11` | Preserved local variables across calls | Callee-saved |
| `x28`–`x31` | `t3`–`t6` | Additional scratch temporaries | Caller-saved |

## Primary 7-Bit Opcode Partition

Every 32-bit machine word decodes onto one of twelve disjoint 7-bit primary `opcode` values ending in `0b11`, or traps with illegal-instruction cause `TrapCause.ILLEGAL_INSN = 2`:

| Primary `opcode` | Format & Group | Legal Secondary Selectors | Trapping Conditions (`mcause = 2`) |
| :---: | :--- | :--- | :--- |
| `0x03` | I-Type Loads | `funct3` in `{0, 1, 2, 4, 5}` (`lb`, `lh`, `lw`, `lbu`, `lhu`) | `funct3` in `{3, 6, 7}` |
| `0x0B` | R-Type Xapex | `funct7 == 0x00` and `funct3` in `{0, 1, 2, 3}` | `funct7 != 0x00` or `funct3 >= 4` |
| `0x0F` | I-Type Ordering | `funct3` in `{0, 1}` (`fence`, `fence.i`) | `funct3 >= 2` |
| `0x13` | I-Type Integer | `funct3` in `{0, 2, 3, 4, 6, 7}`; `1` (`0x00`), `5` (`0x00`/`0x20`) | Invalid shift `funct7` on `funct3` 1 or 5 |
| `0x17` | U-Type PC Offset | `auipc` (no secondary fields) | None |
| `0x23` | S-Type Stores | `funct3` in `{0, 1, 2}` (`sb`, `sh`, `sw`) | `funct3 >= 3` |
| `0x33` | R-Type RV32IM | `funct7 == 0x00` (all `funct3`), `0x01` (RV32M), `0x20` (`funct3` 0, 5) | Other `funct7` or invalid `0x20` sub-code |
| `0x37` | U-Type Upper Load | `lui` (no secondary fields) | None |
| `0x63` | B-Type Branches | `funct3` in `{0, 1, 4, 5, 6, 7}` (`beq`..`bgeu`) | `funct3` in `{2, 3}` |
| `0x67` | I-Type Indirect Jump | `funct3 == 0` (`jalr`) | `funct3 != 0` |
| `0x6F` | J-Type Direct Jump | `jal` (no secondary fields) | None |
| `0x73` | I-Type System / CSR | `funct3 == 0` exact fixed words; `1, 2, 3, 5, 6, 7` valid CSR | Unknown system word, unimplemented CSR, or RO write |

## Base Integer, RV32M, Memory, Branch, System & Xapex Reference

### Common Assembly Pseudoinstructions

Standard assemblers expand convenient shorthands onto base RV32I opcodes with zero extra decoder hardware:

| Assembly Shorthand | Machine Expansion | Architectural Effect |
| :--- | :--- | :--- |
| `nop` | `addi x0, x0, 0` | Advances `pc` by 4 bytes without modifying state |
| `mv rd, rs1` | `addi rd, rs1, 0` | Copies `rs1` into `rd` |
| `li rd, imm` | `addi rd, x0, imm` / `lui` + `addi` | Loads 12-bit constant or biased 32-bit immediate pair |
| `not rd, rs1` | `xori rd, rs1, -1` | Inverts all 32 bits of `rs1` |
| `neg rd, rs1` | `sub rd, x0, rs1` | Computes two's-complement `0 - rs1_u` |
| `seqz rd, rs1` | `sltiu rd, rs1, 1` | Sets `rd = 1` when `rs1 == 0`, else `0` |
| `j off` / `ret` | `jal x0, off` / `jalr x0, 0(x1)` | Unconditional jump / subroutine return |
| `beqz rs1, off` / `bgt rs1, rs2, off` | `beq rs1, x0, off` / `blt rs2, rs1, off` | Zero test and swapped-operand relational branches |

### RV32M Multiply and Divide Corner Semantics

All eight RV32M operations share `opcode = 0x33` and `funct7 = 0x01`, guaranteeing deterministic non-trapping outputs across overflow and divide-by-zero corners:

| Instruction | `funct3` | Output (`rd`) | Divide-by-Zero Output | Signed Overflow (`INT32_MIN / -1`) |
| :--- | :---: | :--- | :--- | :--- |
| `mul` | 0 | `Bits 31..0` of 64-bit product | — | — |
| `mulh` | 1 | `Bits 63..32` of $S_{32} \times S_{32}$ | — | — |
| `mulhsu` | 2 | `Bits 63..32` of $S_{32} \times U_{32}$ | — | — |
| `mulhu` | 3 | `Bits 63..32` of $U_{32} \times U_{32}$ | — | — |
| `div` | 4 | Signed quotient truncated toward 0 | `-1` (`0xFFFF_FFFF`) | `INT32_MIN` (`0x8000_0000`) |
| `divu` | 5 | Unsigned quotient `rs1_u // rs2_u` | `UINT32_MAX` (`0xFFFF_FFFF`) | — |
| `rem` | 6 | Signed remainder matching sign of `rs1_s` | `rs1_s` | `0` |
| `remu` | 7 | Unsigned remainder `rs1_u % rs2_u` | `rs1_u` | — |

### Custom Xapex SIMD Neural Instructions (`opcode = 0x0B`, Non-Standard)

Project-specific Xapex instructions unpack dual signed 16-bit lanes (`Bits 15..0` and `Bits 31..16`) and clamp signed 32-bit updates onto `mac_acc`:

| Mnemonic | `funct3` | Hardware Operation | Register Writeback (`rd`) |
| :--- | :---: | :--- | :--- |
| `mac rd, rs1, rs2` | 0 | `mac_acc = sat32(mac_acc + a0*b0 + a1*b1)` | `u32(mac_acc)` |
| `mac.clr rd, rs1, rs2` | 1 | `mac_acc = sat32(a0*b0 + a1*b1)` | `u32(mac_acc)` |
| `mac.set rd, rs1` | 2 | `mac_acc = s32(rs1)` | `u32(rs1)` |
| `mac.get rd` | 3 | Leaves `mac_acc` unchanged | `u32(mac_acc)` |

## SoC Memory Map and Peripheral Registers

### Address Regions

| Region | Byte Address Range | Capacity | Access Rule | Hardware Role |
| :--- | :--- | :--- | :--- | :--- |
| **Boot ROM** | `0x0000_0000`–`0x0000_3FFF` | 16 KB ($2^{14}$) | Read-Only | Startup ROM (`BOOT_ROM_BASE`) |
| **BRAM** | `0x1000_0000`–`0x1000_FFFF` | 64 KB ($2^{16}$) | Read / Write | Stack, activations, and weights (`BRAM_BASE`) |
| **QSPI Flash** | `0x2000_0000`–`0x20FF_FFFF` | 16 MB ($2^{24}$) | Read-Only | External 4-wire program flash (`QSPI_BASE`) |
| **SDRAM** | `0x4000_0000`–`0x41FF_FFFF` | 32 MB ($2^{25}$) | Read / Write | External working RAM (`SDRAM_BASE`) |
| **CLINT** | `0x8000_0000`–`0x8000_FFFF` | 64 KB ($2^{16}$) | 32-bit MMIO | 64-bit monotonic timer and alarm (`CLINT_BASE`) |
| **UART0** | `0x8001_0000`–`0x8001_FFFF` | 64 KB ($2^{16}$) | 8/32-bit MMIO | Primary serial console port (`UART0_BASE`) |
| **MMIO Stubs** | `0x8002_0000`–`0x8006_FFFF` | Five 64 KB blocks | Read / Write | Reserved motor, sensor, sync, and GPIO blocks |

### CLINT and UART0 Register Map

| Peripheral | Offset | Constant | Valid Widths | Read Behavior | Write Behavior | Reset Default |
| :--- | :---: | :--- | :---: | :--- | :--- | :--- |
| **CLINT** | `0x00` / `0x04` | `ClintReg.MTIME_LO` / `_HI` | 4-byte | Low / high 32 bits of `mtime` | Updates low / high 32 bits | `0` / `0` |
| **CLINT** | `0x08` / `0x0C` | `ClintReg.MTIMECMP_LO` / `_HI` | 4-byte | Low / high 32 bits of `mtimecmp` | Updates low / high 32 bits | `0xFFFF_FFFF` / `0xFFFF_FFFF` |
| **UART0** | `0x00` / `0x04` | `UartReg.TXDATA` / `_RXDATA` | 1- or 4-byte | `0` (TX) / pops `rx_fifo` | Appends byte to `tx_buf` / ignored | Empty |
| **UART0** | `0x08` | `UartReg.STATUS` | 4-byte | `0x03 \| (0x04 if rx_fifo else 0)` | Ignored | `0x03` |
| **UART0** | `0x0C` | `UartReg.BAUDDIV` | 4-byte | Divider ticks per serial bit | Sets `max(1, u32(val))` | `434` |

## Control and Status Register (CSR) Map

All seventeen machine-mode CSRs follow **WARL** masking rules in [`_CSR_SPECS`](../sim/csrs.py#L274-L304) (`misa` traps on write as a project convention):

| CSR Address | Register | Access and WARL Masking | Architectural Role |
| :---: | :--- | :--- | :--- |
| `0x300` | `mstatus` | MIE (`Bit 3`), MPIE (`Bit 7`) writable; MPP fixed `0b11` | Global interrupt switch and saved trap state |
| `0x301` | `misa` | Read-Only `0x4080_1100`; writes trap | Reports RV32 plus I, M, and X extensions |
| `0x304` | `mie` | `Bit 3` (MSIE), `Bit 7` (MTIE), `Bit 11` (MEIE) writable | Per-channel interrupt enable masks |
| `0x305` | `mtvec` | `Bits 31..2` base; `Bits 1..0` snaps $> 1$ to `0` | Handler base and mode (`0` Direct, `1` Vectored) |
| `0x340` | `mscratch` | Full 32-bit Read / Write | Dedicated handler stack-swap word |
| `0x341` | `mepc` | Clears `Bits 1..0` (`val & 0xFFFF_FFFC`) | Saved resume PC across trap |
| `0x342` | `mcause` | Full 32-bit Read / Write | `Bit 31` (`1` IRQ / `0` exception) + cause code |
| `0x343` | `mtval` | Full 32-bit Read / Write | Faulting address or illegal instruction word |
| `0x344` | `mip` | Software (`Bit 3`), External (`Bit 11`) writable; Timer (`Bit 7`) live | Pending interrupt status latches |
| `0xB00` / `0xB80` | `mcycle` / `mcycleh` | Read / Write 64-bit counter halves | Cycle counter |
| `0xB02` / `0xB82` | `minstret` / `minstreth` | Read / Write 64-bit counter halves | Non-trapping retired instruction counter |
| `0xF11`–`0xF14` | `mvendorid`–`mhartid` | Read-Only `0`; writes trap | Static vendor, architecture, implementation, and hart ID |

## Trap Priority Ranking

| Step Priority | Trap Event | `mcause` | Saved `mepc` & `mtval` |
| :---: | :--- | :---: | :--- |
| **1–3** | External (**MEIP**), Software (**MSIP**), Timer (**MTIP**) | `0x8000_000B`, `_0003`, `_0007` | `mepc = cur_pc & 0xFFFF_FFFC`; `mtval = 0` |
| **4–5** | Fetch PC Misaligned / Fetch Access Fault | `0` / `1` | `mepc = cur_pc & 0xFFFF_FFFC`; `mtval = cur_pc` |
| **6** | Illegal Instruction (`opcode`/`funct3`/`funct7`/CSR) | `2` (`TrapCause.ILLEGAL_INSN`) | `mepc = cur_pc & 0xFFFF_FFFC`; `mtval = insn` |
| **7** | `ebreak` / `ecall` | `3` / `11` | `mepc = cur_pc & 0xFFFF_FFFC`; `mtval = cur_pc` / `0` |
| **8** | Taken Branch or Jump Target Misaligned | `0` | `mepc = cur_pc & 0xFFFF_FFFC`; `mtval = target` |
| **9–10** | Load/Store Misaligned (`4`/`6`) & Access Fault (`5`/`7`) | `4`/`6` and `5`/`7` | `mepc = cur_pc & 0xFFFF_FFFC`; `mtval = addr` |
