# Apex Textbook Chapter Index

Compact, auto-generated structural and dependency map (`scripts/build.py`) for isolated textbook reviewers and readers.

## Chapter 1 Instruction Set Architecture (`systems/brain/chapters/01_isa_and_binary_arithmetic.md`, 1022 lines)

| Section | Lines (% Ch.) | Newly Defined Terms & Symbols | First Later Consumers | Visuals |
| :--- | :--- | :--- | :--- | :--- |
| **Sec 1: 1. Software Golden Reference Models** | `L6..L43` (38, 3.7%) | — | — | — |
| ↳ `1.1` Instruction Set Architecture Boundaries | `L12..L43` (32, 3.1%) | Central Processing Unit, CPU, Hardware Description Language | 3.1, 3.2, 3.3, 4.1 | — |
| **Sec 2: 2. Fixed-Width Binary Arithmetic** | `L44..L230` (187, 18.3%) | — | — | — |
| ↳ `2.1` Bitwise Wire Gates and Bit Shifts | `L50..L70` (21, 2.1%) | right to left, Bit $i$, Bits $\text{hi}..\text{lo}$ | 2.2, 2.3 | — |
| ↳ `2.2` Unsigned Binary Integers | `L71..L92` (22, 2.2%) | hexadecimal, unsigned integer interpretation, bijection | 2.5, 2.6, 2.7, 3.4 | — |
| ↳ `2.3` Binary Addition and Carry Propagation | `L93..L114` (22, 2.2%) | Binary addition, carry-out, No Carry ($t_i \in \{0, 1\}$) | 2.5, 2.6 | <BinaryAdditionCarryDiagram /> |
| ↳ `2.4` Modular Rings and Congruence | `L115..L149` (35, 3.4%) | Euclidean division, modular ring, residue class | 2.6, 2.7, 4.1, 4.6 | <UnsignedClockRing /> |
| ↳ `2.5` Two's Complement Signed Integers | `L150..L176` (27, 2.6%) | sign-magnitude, Two's complement, Most Significant Bit, `u32` | 2.6, 4.1, 4.2, 4.4 | <ModularRingAdder /> |
| ↳ `2.6` Unified Addition, Negation, and Subtraction | `L177..L206` (30, 2.9%) | Sign-Agnostic Addition and Subtraction, Negation via Invert Plus One, Subtraction via Invert Plus One | 3.1, 3.4, 5.3 | — |
| ↳ `2.7` Sign-Agnostic Left-Shift Scaling | `L207..L230` (24, 2.3%) | left shift, Unique-in-Window Lemma, Unsigned Exactness | 4.7, 6.1 | — |
| **Sec 3: 3. Core Registers and Instruction Encoding** | `L231..L351` (121, 11.8%) | — | — | — |
| ↳ `3.1` Program Counter and Hardwired Zero Register | `L236..L253` (18, 1.8%) | Program Counter, PC, General-Purpose Register File, `x31`, `rs1`, `rs2`, `imm` | 3.3, 4.1, 4.3, 4.5 | — |
| ↳ `3.2` Instruction Set Extensions and Families | `L254..L267` (14, 1.4%) | 32-bit Base Integer, RV32I, Integer Multiply and Divide, `brain` | 3.3, 3.4, 4.1, 4.4 | — |
| ↳ `3.3` Bitfield Layouts and Offset Reach | `L268..L307` (40, 3.9%) | operation code, Register, Immediate, `insn`, `opcode`, `funct3`, `funct7` | 4.1, 4.3, 4.4, 4.5 | <RiscvFormatMatrix /> |
| ↳ `3.4` Widening Narrow Signed and Unsigned Integers | `L308..L351` (44, 4.3%) | zero extension, sign extension, `int`, `sign_extend`, `s32` | 4.1, 4.2, 4.3, 4.5 | <SignExtensionWidener /> |
| **Sec 4: 4. Integer Arithmetic, Multiplication, and Division** | `L352..L562` (211, 20.6%) | — | — | — |
| ↳ `4.1` Base Integer Operations and Zero Idioms | `L358..L388` (31, 3.0%) | pseudoinstructions, `op2_u`, `rs2_u`, `add`, `addi` | 4.4, 4.6, 4.7, 5.1 | — |
| ↳ `4.2` Right Shifts and Integer Floor Division | `L389..L420` (32, 3.1%) | Logical right shift, arithmetic right shift, floor division, `srl`, `srli`, `sra`, `srai` | 4.6, 4.7, 5.3, 5.4 | <RightShiftComparator /> |
| ↳ `4.3` Equality and Ordered Comparisons | `L421..L434` (14, 1.4%) | ordered comparisons, `UINT32_MAX`, `sltiu` | 4.6, 4.7, 6.1, 8.3 | — |
| ↳ `4.4` Full 32-Bit Constant Construction | `L435..L465` (31, 3.0%) | Load Upper Immediate, Add Upper Immediate to PC, No Carry, `imm20`, `lui`, `auipc`, `hi_lui` | 5.5, 8.1, 8.3 | <LuiBiasCarryDiagram /> |
| ↳ `4.5` Full 64-Bit Integer Multiplication | `L466..L506` (41, 4.0%) | `mul`, `mulh`, `mulhsu`, `mulhu` | 4.7, 7.1 | <Product64SplitDiagram /> |
| ↳ `4.6` Truncating Integer Division Semantics | `L507..L545` (39, 3.8%) | truncating division, Divide-by-Zero Sentinels, Unique Signed Overflow (`INT32_MIN / -1`), `div`, `divu`, `rem`, `remu` | 4.7, 5.3, 5.4 | <TruncatingDivisionComparator /> |
| ↳ `4.7` Integer Signedness Equivalence Summary | `L546..L562` (17, 1.7%) | — | 5.1, 8.3 | — |
| **Sec 5: 5. Memory Map and Bus Peripherals** | `L563..L665` (103, 10.1%) | — | — | — |
| ↳ `5.1` Load and Store Memory Instructions | `L568..L581` (14, 1.4%) | `lbu`, `lhu` | 5.2, 5.4, 6.1, 6.2 | — |
| ↳ `5.2` System-on-Chip Memory Map | `L582..L601` (20, 2.0%) | Memory-Mapped Input/Output, MMIO, System-on-Chip, `BOOT_ROM_BASE`, `BRAM_BASE`, `QSPI_BASE`, `SDRAM_BASE` | — | — |
| ↳ `5.3` Power-of-Two Prefix Decoding | `L602..L613` (12, 1.2%) | — | — | — |
| ↳ `5.4` Natural Alignment and Little-Endian Storage | `L614..L631` (18, 1.8%) | natural alignment, little-endian byte order, `Oracle._exec_load`, `Oracle._exec_store`, `bus_read`, `bus_write` | 6.1, 8.2, Chapter Summary | — |
| ↳ `5.5` Monotonic Timer and Serial Console | `L632..L665` (34, 3.3%) | First-In, First-Out, FIFO, about 86 seconds, `Clint`, `Uart0`, `mtime`, `mtimecmp` | 6.2, 6.3, 8.2, Chapter Summary | <TimerRolloverTearDiagram /> |
| **Sec 6: 6. Control Flow and Trap Handling** | `L666..L827` (162, 15.9%) | — | — | — |
| ↳ `6.1` Conditional Branches and Subroutine Jumps | `L672..L708` (37, 3.6%) | link address, `jal`, `jalr`, `Oracle._exec_branch`, `_exec_jal` | 8.1 | — |
| ↳ `6.2` Control Registers and System Instructions | `L709..L763` (55, 5.4%) | hardware thread, hart, Control and Status Registers, `mstatus`, `_CSR_SPECS`, `misa`, `mie` | 6.3, 7.1, 8.3, Chapter Summary | — |
| ↳ `6.3` Trap Entry and Return Choreography | `L764..L827` (64, 6.3%) | Interrupt Service Routine, ISR, Nested-IRQ Shield, `mepc`, `mcause`, `mtval`, `mret` | 8.1, 8.3, Chapter Summary | — |
| **Sec 7: 7. Custom Neural Multiply-Accumulate Extension** | `L828..L923` (96, 9.4%) | — | — | — |
| ↳ `7.1` Saturating Clamping and Dual-Lane Datapath | `L837..L899` (63, 6.2%) | Saturating arithmetic, Apex Neural Multiply-Accumulate, Xapex, `sat32`, `Oracle`, `s16`, `enc_mac` | 7.2, 8.2, 8.3, Chapter Summary | <XapexMacDatapath /> |
| ↳ `7.2` First-Step Saturation and Order Sensitivity | `L900..L923` (24, 2.3%) | Positive Peak First, Negative Offset First, `INT32_MAX`, `mac` | 8.3, Chapter Summary | — |
| **Sec 8: 8. Unified Decoding and Lockstep Verification** | `L924..L1008` (85, 8.3%) | — | — | — |
| ↳ `8.1` Unified 32-Bit Instruction Decoder | `L931..L957` (27, 2.6%) | `fence`, `beq`, `bgeu`, `ecall` | 8.2, 8.3, Chapter Summary | <RiscvBitfieldDecoder /> |
| ↳ `8.2` Deterministic Fetch and Retirement Priority | `L958..L977` (20, 2.0%) | Pre-Fetch Clock Advance, Pre-Fetch Interrupt Priority, Fetch Alignment and Access Check, `MASK64`, `StepTrace`, `mcycle`, `cur_pc` | 8.3, Chapter Summary | — |
| ↳ `8.3` Precise Faults and Inductive Trace Equivalence | `L978..L1008` (31, 3.0%) | Precise Exception Atomicity, Base Case ($t = 0$), Inductive Step ($t \to t+1$), `minstret`, `next_pc`, `rd_val`, `mem_addr` | — | <OracleStepTracer /> |
| **Chapter Summary: Chapter Summary** | `L1009..L1022` (14, 1.4%) | `trunc_div_s32` | — | — |
