# Apex Textbook Chapter Index

Compact, auto-generated structural and dependency map (`scripts/build.py`) in book order for reviewers and readers.

## Chapter 1 Instruction Set Architecture (`systems/brain/chapters/01_isa_and_binary_arithmetic.md`, 1028 lines)

| Section | Lines (% Ch.) | Newly Defined Terms & Symbols | First Later Consumers | Visuals |
| :--- | :--- | :--- | :--- | :--- |
| **Sec 1: 1. Software Golden Reference Models** | `L6..L43` (38, 3.7%) | — | — | — |
| ↳ `1.1` Instruction Set Architecture Boundaries | `L12..L43` (32, 3.1%) | Central Processing Unit, CPU, Hardware Description Language | 3.1, 3.2, 3.3, 4.1 | — |
| **Sec 2: 2. Fixed-Width Binary Arithmetic** | `L44..L233` (190, 18.5%) | — | — | — |
| ↳ `2.1` Bitwise Wire Gates and Bit Shifts | `L50..L73` (24, 2.3%) | right to left, Bit $i$, Bits $\text{hi}..\text{lo}$, `NOT` | 2.2, 2.3, 2.4, 3.2 | <BitwiseGatePanel /> |
| ↳ `2.2` Unsigned Binary Integers | `L74..L95` (22, 2.1%) | hexadecimal, unsigned integer interpretation, bijection | 2.5, 2.6, 2.7, 3.4 | — |
| ↳ `2.3` Binary Addition and Carry Propagation | `L96..L117` (22, 2.1%) | Binary addition, carry-out, No Carry ($t_i \in \{0, 1\}$) | 2.5, 2.6 | <BinaryAdditionCarryDiagram /> |
| ↳ `2.4` Modular Rings and Congruence | `L118..L152` (35, 3.4%) | Euclidean division, modular ring, residue class | 2.6, 2.7, 4.1, 4.6 | <UnsignedClockRing /> |
| ↳ `2.5` Two's Complement Signed Integers | `L153..L179` (27, 2.6%) | sign-magnitude, Two's complement, Most Significant Bit, `u32` | 2.6, 4.1, 4.2, 4.4 | <ModularRingAdder /> |
| ↳ `2.6` Unified Addition, Negation, and Subtraction | `L180..L209` (30, 2.9%) | Sign-Agnostic Addition and Subtraction, Negation via Invert Plus One, Subtraction via Invert Plus One | 3.1, 3.4, 5.3 | — |
| ↳ `2.7` Sign-Agnostic Left-Shift Scaling | `L210..L233` (24, 2.3%) | left shift, Unique-in-Window Lemma, Unsigned Exactness | 4.7, 6.1 | — |
| **Sec 3: 3. Core Registers and Instruction Encoding** | `L234..L354` (121, 11.8%) | — | — | — |
| ↳ `3.1` Program Counter and Hardwired Zero Register | `L239..L256` (18, 1.8%) | Program Counter, PC, General-Purpose Register File, `x31`, `rs1`, `rs2`, `imm` | 3.3, 4.1, 4.3, 4.5 | — |
| ↳ `3.2` Instruction Set Extensions and Families | `L257..L270` (14, 1.4%) | 32-bit Base Integer, RV32I, Integer Multiply and Divide, `brain` | 3.3, 3.4, 4.1, 4.4 | — |
| ↳ `3.3` Bitfield Layouts and Offset Reach | `L271..L310` (40, 3.9%) | operation code, Register, Immediate, `insn`, `opcode`, `funct3`, `funct7` | 4.1, 4.3, 4.4, 4.5 | <RiscvFormatMatrix /> |
| ↳ `3.4` Widening Narrow Signed and Unsigned Integers | `L311..L354` (44, 4.3%) | zero extension, sign extension, `int`, `sign_extend`, `s32` | 4.1, 4.2, 4.3, 4.5 | <SignExtensionWidener /> |
| **Sec 4: 4. Integer Arithmetic, Multiplication, and Division** | `L355..L569` (215, 20.9%) | — | — | — |
| ↳ `4.1` Base Integer Operations and Zero Idioms | `L361..L391` (31, 3.0%) | pseudoinstructions, `op2_u`, `rs2_u`, `add`, `addi` | 4.4, 4.6, 4.7, 5.1 | — |
| ↳ `4.2` Right Shifts and Integer Floor Division | `L392..L423` (32, 3.1%) | Logical right shift, arithmetic right shift, floor division, `srl`, `srli`, `sra`, `srai` | 4.6, 4.7, 5.3, 5.4 | <RightShiftComparator /> |
| ↳ `4.3` Equality and Ordered Comparisons | `L424..L437` (14, 1.4%) | ordered comparisons, `UINT32_MAX`, `sltiu` | 4.6, 4.7, 6.1, 8.3 | — |
| ↳ `4.4` Full 32-Bit Constant Construction | `L438..L470` (33, 3.2%) | Load Upper Immediate, Add Upper Immediate to PC, No Carry, `imm20`, `lui`, `auipc`, `hi_lui` | 5.5, 8.1, 8.3 | <LuiBiasCarryDiagram /> |
| ↳ `4.5` Full 64-Bit Integer Multiplication | `L471..L513` (43, 4.2%) | `mul`, `mulh`, `mulhsu`, `mulhu` | 4.7, 7.1 | <Product64SplitDiagram /> |
| ↳ `4.6` Truncating Integer Division Semantics | `L514..L552` (39, 3.8%) | truncating division, Divide-by-Zero Sentinels, Unique Signed Overflow (`INT32_MIN / -1`), `div`, `divu`, `rem`, `remu` | 4.7, 5.3, 5.4 | <TruncatingDivisionComparator /> |
| ↳ `4.7` Integer Signedness Equivalence Summary | `L553..L569` (17, 1.7%) | — | 5.1, 8.3 | — |
| **Sec 5: 5. Memory Map and Bus Peripherals** | `L570..L679` (110, 10.7%) | — | — | — |
| ↳ `5.1` Load and Store Memory Instructions | `L575..L588` (14, 1.4%) | `lbu`, `lhu` | 5.2, 5.4, 6.1, 6.2 | — |
| ↳ `5.2` System-on-Chip Memory Map | `L589..L608` (20, 1.9%) | Memory-Mapped Input/Output, MMIO, System-on-Chip, `BOOT_ROM_BASE`, `BRAM_BASE`, `QSPI_BASE`, `SDRAM_BASE` | — | — |
| ↳ `5.3` Power-of-Two Prefix Decoding | `L609..L623` (15, 1.5%) | — | — | <MemoryMapDiagram /> |
| ↳ `5.4` Natural Alignment and Little-Endian Storage | `L624..L645` (22, 2.1%) | natural alignment, little-endian byte order, `Oracle._exec_load`, `Oracle._exec_store`, `bus_read`, `bus_write` | 6.1, 8.2, Chapter Summary | <LittleEndianByteLanes /> |
| ↳ `5.5` Monotonic Timer and Serial Console | `L646..L679` (34, 3.3%) | First-In, First-Out, FIFO, about 86 seconds, `Clint`, `Uart0`, `mtime`, `mtimecmp` | 6.2, 6.3, 8.2, Chapter Summary | <TimerRolloverTearDiagram /> |
| **Sec 6: 6. Control Flow and Trap Handling** | `L680..L833` (154, 15.0%) | — | — | — |
| ↳ `6.1` Conditional Branches and Subroutine Jumps | `L686..L722` (37, 3.6%) | link address, `jal`, `jalr`, `Oracle._exec_branch`, `_exec_jal` | 8.1 | — |
| ↳ `6.2` Control Registers and System Instructions | `L723..L777` (55, 5.4%) | hardware thread, hart, Control and Status Registers, `mstatus`, `_CSR_SPECS`, `misa`, `mie` | 6.3, 7.1, 8.3, Chapter Summary | — |
| ↳ `6.3` Trap Entry and Return Choreography | `L778..L833` (56, 5.4%) | Interrupt Service Routine, ISR, Nested-IRQ Shield, `mepc`, `mcause`, `mtval`, `mret` | 8.1, 8.3, Chapter Summary | <TrapChoreographyDiagram /> |
| **Sec 7: 7. Custom Neural Multiply-Accumulate Extension** | `L834..L929` (96, 9.3%) | — | — | — |
| ↳ `7.1` Saturating Clamping and Dual-Lane Datapath | `L843..L905` (63, 6.1%) | Saturating arithmetic, Apex Neural Multiply-Accumulate, Xapex, `sat32`, `Oracle`, `s16`, `enc_mac` | 7.2, 8.2, 8.3, Chapter Summary | <XapexMacDatapath /> |
| ↳ `7.2` First-Step Saturation and Order Sensitivity | `L906..L929` (24, 2.3%) | Positive Peak First, Negative Offset First, `INT32_MAX`, `mac` | 8.3, Chapter Summary | — |
| **Sec 8: 8. Unified Decoding and Lockstep Verification** | `L930..L1014` (85, 8.3%) | — | — | — |
| ↳ `8.1` Unified 32-Bit Instruction Decoder | `L937..L963` (27, 2.6%) | `fence`, `beq`, `bgeu`, `ebreak` | 8.2, 8.3, Chapter Summary | <RiscvBitfieldDecoder /> |
| ↳ `8.2` Deterministic Fetch and Retirement Priority | `L964..L983` (20, 1.9%) | Pre-Fetch Clock Advance, Pre-Fetch Interrupt Priority, Fetch Alignment and Access Check, `MASK64`, `StepTrace`, `mcycle`, `cur_pc` | 8.3, Chapter Summary | — |
| ↳ `8.3` Precise Faults and Inductive Trace Equivalence | `L984..L1014` (31, 3.0%) | Precise Exception Atomicity, Base Case ($t = 0$), Inductive Step ($t \to t+1$), `minstret`, `next_pc`, `rd_val`, `mem_addr` | — | <OracleStepTracer /> |
| **Chapter Summary: Chapter Summary** | `L1015..L1028` (14, 1.4%) | `trunc_div_s32` | — | — |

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
