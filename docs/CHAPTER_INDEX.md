# Apex Textbook Chapter Index

Compact, auto-generated structural and dependency map (`scripts/build.py`) in book order for reviewers and readers.

## Chapter 1 Instruction Set Architecture (`systems/brain/chapters/01_isa_and_binary_arithmetic.md`, 674 lines)

| Section | Lines (% Ch.) | Newly Defined Terms & Symbols | First Later Consumers | Visuals |
| :--- | :--- | :--- | :--- | :--- |
| **Sec 1: 1. Instruction Execution Loop and Golden Model** | `L17..L79` (63, 9.3%) | — | — | — |
| ↳ `1.1` Running a Live Array-Sum Loop First | `L22..L49` (28, 4.2%) | registers, assembly syntax, immediate, `x31`, `rs1`, `rs2`, `imm` | 1.2, 2.4, 3.1, 3.2 | <CpuLoopDiagram /> |
| ↳ `1.2` Instruction Set Architecture Boundaries | `L50..L79` (30, 4.5%) | Central Processing Unit, CPU, Hardware Description Language | 3.1, 3.3, 4.4, 5.2 | — |
| **Sec 2: 2. Fixed-Width Binary Arithmetic** | `L80..L205` (126, 18.7%) | — | — | — |
| ↳ `2.1` Bitwise Wire Gates and Bit Shifts | `L85..L102` (18, 2.7%) | right to left, Bits 3..0, Bit $i$ | 2.2, 2.3, 6.2 | — |
| ↳ `2.2` Unsigned Binary Integers | `L103..L120` (18, 2.7%) | hexadecimal, unsigned integer interpretation, bijection | 2.5, 2.6, 2.7, 3.3 | — |
| ↳ `2.3` Binary Addition and Carry Propagation | `L121..L131` (11, 1.6%) | Binary addition, carry-out, No Carry ($t_i \in \{0, 1\}$) | 2.5, 2.6, Check Your Understa, Telescoping Column | — |
| ↳ `2.4` Modular Rings and Congruence | `L132..L156` (25, 3.7%) | Euclidean division, residue class, modular ring | 2.6, 4.1, Modular Congruence | <UnsignedClockRing /> |
| ↳ `2.5` Two's Complement Signed Integers | `L157..L174` (18, 2.7%) | sign-magnitude, Two's complement, Most Significant Bit, `u32` | 2.6, 4.1, 4.4, 4.5 | <ModularRingAdder /> |
| ↳ `2.6` Unified Addition, Negation, and Subtraction | `L175..L197` (23, 3.4%) | Shared Add and Subtract, Negation and Subtraction via Invert-Plus-One | Check Your Understa | — |
| ↳ `2.7` Sign-Agnostic Left-Shift Scaling | `L198..L205` (8, 1.2%) | left shift, Takeaway | 3.3, 4.5, 5.3, 6.2 | — |
| **Sec 3: 3. Registers, ABI Conventions, and Encoding** | `L206..L280` (75, 11.1%) | — | — | — |
| ↳ `3.1` Program Counter, Hardwired Zero, and ABI Roles | `L210..L230` (21, 3.1%) | Application Binary Interface, ABI, Return address, `Oracle`, `Oracle._set_reg`, `zero`, `x10` | 3.2, 3.3, 4.1, 4.2 | — |
| ↳ `3.2` Bitfield Layouts and Offset Reach | `L231..L256` (26, 3.9%) | RV32I, RV32M, Zicsr, `insn`, `opcode`, `funct3`, `funct7` | 3.3, 4.1, 4.4, 4.5 | <RiscvFormatMatrix /> |
| ↳ `3.3` Widening Narrow Signed and Unsigned Integers | `L257..L280` (24, 3.6%) | zero extension, sign extension, `sign_extend`, `s32` | 4.1, 4.3, 4.4, 4.5 | <SignExtensionWidener /> |
| **Sec 4: 4. Integer Arithmetic, Shifts, and Division** | `L281..L382` (102, 15.1%) | — | — | — |
| ↳ `4.1` Base Integer Operations and Pseudoinstructions | `L285..L303` (19, 2.8%) | Arithmetic Logic Unit, ALU, `op2_u`, `rs2_u`, `shamt`, `sll` | 4.5 | — |
| ↳ `4.2` Right Shifts and Integer Floor Division | `L304..L323` (20, 3.0%) | Logical right shift, arithmetic right shift, floor division, `srl`, `sra` | 4.5, Key Ideas, Check Your Understa | <RightShiftComparator /> |
| ↳ `4.3` Equality and Ordered Comparisons | `L324..L333` (10, 1.5%) | ordered comparisons, `UINT32_MAX` | 4.5, Power-of-Two Addre | — |
| ↳ `4.4` Full 32-Bit Constant Construction | `L334..L354` (21, 3.1%) | Load Upper Immediate, Add Upper Immediate to PC, When `Bit 11 == 0` (`0x1234_5123`), `lui`, `addi`, `auipc`, `cur_pc` | 4.5, 6.1, 6.2, 7.2 | — |
| ↳ `4.5` Full 64-Bit Multiplication and Truncating Division | `L355..L382` (28, 4.2%) | truncating division, `mul`, `mulh`, `mulhsu`, `mulhu` | Key Ideas, Check Your Understa, Upper-Half Product | — |
| **Sec 5: 5. Memory Map, Alignment, and MMIO Devices** | `L383..L432` (50, 7.4%) | — | — | — |
| ↳ `5.1` Load, Store, and Address Decoding | `L387..L402` (16, 2.4%) | Read-Only Memory, ROM, Block RAM, `lbu`, `lhu`, `UART0` | 5.2, 5.3, Key Ideas | <MemoryMapDiagram /> |
| ↳ `5.2` Natural Alignment and Little-Endian Storage | `L403..L418` (16, 2.4%) | natural alignment, little-endian, `Oracle._exec_load`, `_exec_store`, `bus_read`, `bus_write` | 5.3, 6.1, 8.1, 8.2 | <LittleEndianByteLanes /> |
| ↳ `5.3` Monotonic Timer and Serial Console | `L419..L432` (14, 2.1%) | rollover tear, `Clint`, `mtime`, `mtimecmp`, `rx_fifo` | 6.2, 8.1, Key Ideas, Check Your Understa | — |
| **Sec 6: 6. Control Flow, System Registers, and Traps** | `L433..L488` (56, 8.3%) | — | — | — |
| ↳ `6.1` Conditional Branches and Subroutine Jumps | `L437..L450` (14, 2.1%) | `beq`, `blt`, `bge`, `bltu` | 8.2 | — |
| ↳ `6.2` Control Registers and Atomic Trap Choreography | `L451..L488` (38, 5.6%) | Control and Status Registers, CSRs, Machine mode, `misa`, `mcycle`, `mcycleh`, `minstret` | 8.1, Check Your Understa | <TrapChoreographyDiagram /> |
| **Sec 7: 7. Custom Neural Multiply-Accumulate Extension** | `L489..L547` (59, 8.8%) | — | — | — |
| ↳ `7.1` Fixed-Point Q15 Quantization and BRAM Budget | `L493..L501` (9, 1.3%) | Multi-Layer Perceptron, MLP, Q15 fixed-point, `srai` | — | — |
| ↳ `7.2` Saturating Clamping and Dual-Lane Datapath | `L502..L547` (46, 6.8%) | Apex Neural Multiply-Accumulate, Twin 16-Bit Lanes Inside `18x18` DSP Slices, Digital Signal Processing, `brain`, `sat32`, `s16`, `mac` | 8.1, 8.2, Key Ideas, First-Step Saturat | <XapexMacDatapath /> |
| **Sec 8: 8. Unified Decoding and Lockstep Verification** | `L548..L587` (40, 5.9%) | — | — | — |
| ↳ `8.1` Deterministic Decode and Pre-Fetch Priority | `L552..L561` (10, 1.5%) | — | 8.2, Key Ideas | — |
| ↳ `8.2` StepTrace Observability Tradeoff | `L562..L587` (26, 3.9%) | `StepTrace`, `next_pc`, `mtvec`, `rd_val` | Key Ideas, Check Your Understa | <OracleStepTracer /> |
| **Key Ideas: Key Ideas** | `L588..L598` (11, 1.6%) | Program before hardware, Modular two's-complement unity, Stationary decoding columns, `rem` | Check Your Understa | — |
| **Check Your Understa: Check Your Understanding** | `L599..L609` (11, 1.6%) | `hi1`, `hi2`, `mscratch` | — | — |
| **Derivations: Derivations** | `L610..L674` (65, 9.6%) | — | — | — |
| ↳ `Bijection Uniquene` Bijection Uniqueness of Unsigned Numbers | `L614..L619` (6, 0.9%) | — | Power-of-Two Addre | — |
| ↳ `Telescoping Column` Telescoping Column Carry Sum | `L620..L628` (9, 1.3%) | — | — | — |
| ↳ `Modular Congruence` Modular Congruence Preservation and Unique-in-Window Lemma | `L629..L638` (10, 1.5%) | — | — | — |
| ↳ `Exactness Bounds f` Exactness Bounds for Sign-Agnostic Left Shifts | `L639..L650` (12, 1.8%) | — | — | — |
| ↳ `Correctness of Bit` Correctness of Bitwise Sign Extension | `L651..L656` (6, 0.9%) | — | — | — |
| ↳ `Upper-Half Product` Upper-Half Product Bounds | `L657..L663` (7, 1.0%) | — | — | — |
| ↳ `Power-of-Two Addre` Power-of-Two Address Prefix Equivalence | `L664..L669` (6, 0.9%) | — | — | — |
| ↳ `First-Step Saturat` First-Step Saturation and Accumulation Order | `L670..L674` (5, 0.7%) | — | — | — |

## Chapter 2 Combinational and Sequential Logic (`systems/brain/chapters/02_combinational_and_sequential_logic.md`, 423 lines)

| Section | Lines (% Ch.) | Newly Defined Terms & Symbols | First Later Consumers | Visuals |
| :--- | :--- | :--- | :--- | :--- |
| **Sec 1: 1. Stateless Combinational Circuits** | `L30..L120` (91, 21.5%) | — | — | — |
| ↳ `1.1` Switches, Transistors, and CMOS Gates | `L36..L68` (33, 7.8%) | combinational circuit, Metal-Oxide-Semiconductor Field-Effect Transistor, MOSFET, `NOT`, `NAND`, `NOR` | 1.2, 1.3, 4.1, 4.2 | <CmosGateVisualizer /> |
| ↳ `1.2` Fan-In Scaling and Critical Paths | `L69..L84` (16, 3.8%) | propagation delay, critical path, CMOS inverting stage | 2.2, 4.2, Check Your Understa | <MuxCriticalPathDiagram /> |
| ↳ `1.3` Programmable FPGA Logic Cells | `L85..L102` (18, 4.3%) | Field-Programmable Gate Array, Configurable Logic Tiles, programmable switch-matrix, `MUX2_LUT5`, `MUX2_LUT8` | Key Ideas | <FpgaFabricMatrixDiagram />, <FpgaLutVisualizer /> |
| ↳ `1.4` Combinational Logic in SystemVerilog | `L103..L120` (18, 4.3%) | continuous assignment, inferred latch, RV32I, `logic`, `assign`, `always_comb`, `case` | 2.2, 2.4, 3.1, 3.3 | — |
| **Sec 2: 2. Binary Adders and Carry Propagation** | `L121..L233` (113, 26.7%) | — | — | — |
| ↳ `2.1` Half Adders and Full Adders | `L126..L152` (27, 6.4%) | half adder, full adder | 2.2 | <HalfFullAdderDiagram /> |
| ↳ `2.2` Ripple-Carry Delay Scaling | `L153..L163` (11, 2.6%) | ripple-carry adder | — | <RippleCarryVisualizer /> |
| ↳ `2.3` Why Carry Lookahead Beats Ripple on Custom Silicon | `L164..L209` (46, 10.9%) | Carry Generate ($G_i = a_i \land b_i$), Carry Propagate ($P_i = a_i \oplus b_i$), Carry Kill ($G_i = P_i = 0$) | 2.4, Key Ideas, Check Your Understa | <CarryLookaheadTreeVisualizer /> |
| ↳ `2.4` Dedicated Carry Chains on FPGA Fabric | `L210..L233` (24, 5.7%) | Yosys, Gowin carry slices, place-and-route | 5.2, Check Your Understa | <FpgaCarryChainVisualizer /> |
| **Sec 3: 3. Unified Subtraction and Comparisons** | `L234..L299` (66, 15.6%) | — | — | — |
| ↳ `3.1` Shared Adder and Subtractor Datapath | `L239..L250` (12, 2.8%) | `is_sub`, `ADD`, `SUB`, `SLT` | 3.2, 3.3, 5.1, 5.2 | <AdderSubtractorMuxDiagram /> |
| ↳ `3.2` Unsigned Comparison from Carry Out | `L251..L267` (17, 4.0%) | No Borrow ($a \ge b$), Borrow Required ($a < b$), `carry_out` | 3.3, 5.1, Key Ideas, Check Your Understa | <UnsignedBorrowThresholdDiagram /> |
| ↳ `3.3` Signed Comparison and Overflow Correction | `L268..L299` (32, 7.6%) | signed overflow flag, `adder_subtractor`, `sum`, `lt_signed`, `lt_unsigned` | 5.1, 5.2, Key Ideas, Check Your Understa | <AluComparatorDiagram /> |
| **Sec 4: 4. Logarithmic Barrel Shifter** | `L300..L342` (43, 10.2%) | — | — | — |
| ↳ `4.1` Five-Stage Binary Multiplexer Cascade | `L305..L319` (15, 3.5%) | `shamt`, `fill_bit`, `SRL`, `SRA` | 4.2, 5.1 | <BarrelShifterCascadeDiagram /> |
| ↳ `4.2` Shared Shifter with Bit Reversal | `L320..L342` (23, 5.4%) | `is_left`, `SLL`, `barrel_shifter` | 5.2, Key Ideas, Check Your Understa | <BarrelShifterVisualizer /> |
| **Sec 5: 5. Complete ALU Integration and Verification** | `L343..L397` (55, 13.0%) | — | — | — |
| ↳ `5.1` Four-Bit Operation Encoding and Multiplexer | `L348..L379` (32, 7.6%) | `funct3`, `alt`, `SLLI`, `SRLI` | 5.2 | <AluDatapathExplorer /> |
| ↳ `5.2` Verilator Simulation and Oracle Lockstep | `L380..L397` (18, 4.3%) | Verilator, Cocotb, `Makefile`, `Oracle`, `zero`, `expected_alu` | Key Ideas, Check Your Understa | — |
| **Key Ideas: Key Ideas** | `L398..L408` (11, 2.6%) | Lumped $RC$ fan-in limits, FPGA LUT4 vs. custom silicon, Why FPGAs ship carry spines | — | — |
| **Check Your Understa: Check Your Understanding** | `L409..L423` (15, 3.5%) | sequential logic, `default`, `ALU_ADD`, `brain` | — | — |
