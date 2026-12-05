# Apex Textbook Chapter Index

Compact, auto-generated structural and dependency map (`scripts/build.py`) in book order for reviewers and readers.

## Chapter 1 Digital Silicon and FPGA Architecture (`systems/brain/chapters/01_digital_silicon_and_fpga_architecture.md`, 415 lines)

| Section | Lines (% Ch.) | Newly Defined Terms & Symbols | First Later Consumers | Visuals |
| :--- | :--- | :--- | :--- | :--- |
| **Sec 1: 1. Transistors, CMOS Gates, and Combinational Verilog** | `L16..L105` (90, 21.7%) | — | — | — |
| ↳ `1.1` MOSFET Switches and Complementary CMOS Gates | `L21..L53` (33, 8.0%) | combinational circuit, Metal-Oxide-Semiconductor Field-Effect Transistor, MOSFET, `NOT`, `NAND`, `NOR` | 1.2, 1.3, 2.1, 2.2 | <CmosGateVisualizer /> |
| ↳ `1.2` Expressing Gates and Muxes in SystemVerilog | `L54..L86` (33, 8.0%) | Hardware Description Language, HDL, continuous assignment, `logic`, `assign`, `always_comb`, `case` | 1.3, 2.2, 2.3, 2.4 | — |
| ↳ `1.3` Fan-In Scaling and Critical Paths | `L87..L105` (19, 4.6%) | propagation delay, critical path, CMOS inverting stages | 2.3, Check Your… | <MuxCriticalPathDiagram /> |
| **Sec 2: 2. CMOS Latches, Flip-Flops, and Sequential Verilog** | `L106..L236` (131, 31.6%) | — | — | — |
| ↳ `2.1` Cross-Coupled Feedback and the SR Latch | `L111..L133` (23, 5.5%) | bistable, SR latch, `Inv1`, `Inv2` | 2.2 | mermaid:L124 |
| ↳ `2.2` CMOS D Latches and Master-Slave Flip-Flops | `L134..L175` (42, 10.1%) | transmission gate, level-sensitive D latch, Transparent Phase (`clk = 1`), `clk`, `Q_m`, `always_ff` | 2.3, 2.4, 3.3, 4.2 | <CmosLatchFlipFlopDiagram />, <LatchVsFlipFlopDiagram /> |
| ↳ `2.3` Clock Period, Setup, and Hold Windows | `L176..L194` (19, 4.6%) | contamination clock-to-Q delay, propagation clock-to-Q delay, contamination delay | — | <ClockTimingBudgetVisualizer /> |
| ↳ `2.4` Finite-State Machines in Hardware | `L195..L236` (42, 10.1%) | Finite-State Machine, FSM, Moore | — | mermaid:L203 |
| **Sec 3: 3. Semiconductor Memory Architecture** | `L237..L296` (60, 14.5%) | — | — | — |
| ↳ `3.1` The Six-Transistor CMOS SRAM Bitcell | `L242..L255` (14, 3.4%) | 6T SRAM bitcell, Wordline, Bitlines, `Hold`, `Read` | 3.2, 3.3, 4.1, 4.2 | <SramCellDiagram /> |
| ↳ `3.2` Addressable Memory Arrays and Multi-Port Scaling | `L256..L268` (13, 3.1%) | 2R1W, 1R1W | 3.3, Check Your… | <MemoryArrayDiagram /> |
| ↳ `3.3` Memory Tiers and SystemVerilog Array Synthesis | `L269..L296` (28, 6.7%) | Synchronous Dynamic RAM, SDRAM, Flash, `rst_n` | 4.4 | — |
| **Sec 4: 4. Programmable FPGA Fabric and Compilation** | `L297..L394` (98, 23.6%) | — | — | — |
| ↳ `4.1` Configuration SRAM and Lookup Tables | `L302..L320` (19, 4.6%) | lookup tables, LUTs, LUT4, `XOR`, `MUX`, `LUT6`, `LUT8` | 4.2, 4.4 | <FpgaLutVisualizer /> |
| ↳ `4.2` Complete Configurable Logic Tile Anatomy | `L321..L337` (17, 4.1%) | Configurable Logic Tile, Configurable Function Unit, CFU, `CLS0`, `CLS3`, `CLS2`, `LUT4_0` | Key Ideas | <FpgaLogicTileDiagram /> |
| ↳ `4.3` Programmable Interconnect and Switch Matrices | `L338..L354` (17, 4.1%) | routing tracks, Connection Box, CB, `West` | 4.4 | <FpgaSwitchMatrixDiagram /> |
| ↳ `4.4` Whole-Chip Floorplan and Compilation Flow | `L355..L394` (40, 9.6%) | 2,592 Logic Tiles (CFUs), 46 Hardened Block SRAM (BSRAM) Blocks, 4 Phase-Locked Loops (PLLs) and Global Clock Tree, `RAM16SDP4` | Check Your… | <FpgaFabricMatrixDiagram />, mermaid:L381 |
| **Key Ideas: Key Ideas** | `L395..L405` (11, 2.7%) | Complementary CMOS and lumped $RC$ limits, Transistor-level sequential storage, Setup vs. hold asymmetry, `Reg0`, `Reg1` | — | — |
| **Check Your…: Check Your Understanding** | `L406..L415` (10, 2.4%) | — | — | — |

## Chapter 2 Instruction Set Architecture (`systems/brain/chapters/02_isa_and_binary_arithmetic.md`, 673 lines)

| Section | Lines (% Ch.) | Newly Defined Terms & Symbols | First Later Consumers | Visuals |
| :--- | :--- | :--- | :--- | :--- |
| **Sec 1: 1. Instruction Execution Loop and Golden Model** | `L17..L78` (62, 9.2%) | — | — | — |
| ↳ `1.1` Running a Live Array-Sum Loop First | `L22..L49` (28, 4.2%) | registers, assembly syntax, immediate, `x31`, `rs1`, `rs2`, `imm` | 1.2, 2.4, 3.1, 3.2 | <CpuLoopDiagram /> |
| ↳ `1.2` Instruction Set Architecture Boundaries | `L50..L78` (29, 4.3%) | Central Processing Unit, CPU, softcore processor | 3.1, 3.3, 4.4, 5.2 | mermaid:L66 |
| **Sec 2: 2. Fixed-Width Binary Arithmetic** | `L79..L204` (126, 18.7%) | — | — | — |
| ↳ `2.1` Bitwise Wire Gates and Bit Shifts | `L84..L101` (18, 2.7%) | right to left, Bits 3..0, Bit $i$ | 2.2, 2.3, 6.2 | — |
| ↳ `2.2` Unsigned Binary Integers | `L102..L119` (18, 2.7%) | hexadecimal, unsigned integer interpretation, bijection | 2.5, 2.6, 2.7, 3.3 | — |
| ↳ `2.3` Binary Addition and Carry Propagation | `L120..L130` (11, 1.6%) | Binary addition, carry-out, No Carry ($t_i \in \{0, 1\}$) | 2.5, 2.6, Check Your…, Telescoping Column… | — |
| ↳ `2.4` Modular Rings and Congruence | `L131..L155` (25, 3.7%) | Euclidean division, residue class, modular ring | 2.6, 4.1, Modular Congruence… | <UnsignedClockRing /> |
| ↳ `2.5` Two's Complement Signed Integers | `L156..L173` (18, 2.7%) | sign-magnitude, Two's complement, Most Significant Bit, `u32` | 2.6, 4.1, 4.4, 4.5 | <ModularRingAdder /> |
| ↳ `2.6` Unified Addition, Negation, and Subtraction | `L174..L196` (23, 3.4%) | Shared Add and Subtract, Negation and Subtraction via Invert-Plus-One | Check Your… | — |
| ↳ `2.7` Sign-Agnostic Left-Shift Scaling | `L197..L204` (8, 1.2%) | left shift, Takeaway | 3.3, 4.5, 5.3, 6.2 | — |
| **Sec 3: 3. Registers, ABI Conventions, and Encoding** | `L205..L279` (75, 11.1%) | — | — | — |
| ↳ `3.1` Program Counter, Hardwired Zero, and ABI Roles | `L209..L229` (21, 3.1%) | Application Binary Interface, ABI, Return address, `Oracle`, `Oracle._set_reg`, `zero`, `x10` | 3.3, 4.1, 4.2, 4.5 | — |
| ↳ `3.2` Bitfield Layouts and Offset Reach | `L230..L255` (26, 3.9%) | RV32I, RV32M, Zicsr, `insn`, `opcode`, `funct3`, `funct7` | 3.3, 4.1, 4.4, 4.5 | <RiscvFormatMatrix /> |
| ↳ `3.3` Widening Narrow Signed and Unsigned Integers | `L256..L279` (24, 3.6%) | zero extension, sign extension, `sign_extend`, `s32` | 4.1, 4.3, 4.4, 4.5 | <SignExtensionWidener /> |
| **Sec 4: 4. Integer Arithmetic, Shifts, and Division** | `L280..L381` (102, 15.2%) | — | — | — |
| ↳ `4.1` Base Integer Operations and Pseudoinstructions | `L284..L302` (19, 2.8%) | Arithmetic Logic Unit, ALU, `op2_u`, `rs2_u`, `shamt`, `sll` | 4.5 | — |
| ↳ `4.2` Right Shifts and Integer Floor Division | `L303..L322` (20, 3.0%) | Logical right shift, arithmetic right shift, floor division, `srl`, `sra` | 4.5, Key Ideas, Check Your… | <RightShiftComparator /> |
| ↳ `4.3` Equality and Ordered Comparisons | `L323..L332` (10, 1.5%) | ordered comparisons, `UINT32_MAX` | 4.5, Power-of-Two… | — |
| ↳ `4.4` Full 32-Bit Constant Construction | `L333..L353` (21, 3.1%) | Load Upper Immediate, Add Upper Immediate to PC, When `Bit 11 == 0` (`0x1234_5123`), `lui`, `addi`, `auipc`, `cur_pc` | 4.5, 6.1, 6.2, 7.2 | — |
| ↳ `4.5` Full 64-Bit Multiplication and Truncating Division | `L354..L381` (28, 4.2%) | truncating division, `mul`, `mulh`, `mulhsu`, `mulhu` | Key Ideas, Check Your…, Upper-Half Product… | — |
| **Sec 5: 5. Memory Map, Alignment, and MMIO Devices** | `L382..L431` (50, 7.4%) | — | — | — |
| ↳ `5.1` Load, Store, and Address Decoding | `L386..L401` (16, 2.4%) | Read-Only Memory, ROM, Block RAM, `lbu`, `lhu`, `UART0` | 5.2, 5.3, Key Ideas | <MemoryMapDiagram /> |
| ↳ `5.2` Natural Alignment and Little-Endian Storage | `L402..L417` (16, 2.4%) | natural alignment, little-endian, `Oracle._exec_load`, `_exec_store`, `bus.read`, `bus.write` | 5.3, 6.1, 8.1, 8.2 | <LittleEndianByteLanes /> |
| ↳ `5.3` Monotonic Timer and Serial Console | `L418..L431` (14, 2.1%) | rollover tear, `Clint`, `mtime`, `mtimecmp`, `rx_fifo` | 6.2, 8.1, Key Ideas, Check Your… | — |
| **Sec 6: 6. Control Flow, System Registers, and Traps** | `L432..L487` (56, 8.3%) | — | — | — |
| ↳ `6.1` Conditional Branches and Subroutine Jumps | `L436..L449` (14, 2.1%) | `beq`, `blt`, `bge`, `bltu` | 8.2 | — |
| ↳ `6.2` Control Registers and Atomic Trap Choreography | `L450..L487` (38, 5.6%) | Control and Status Registers, CSRs, Machine mode, `misa`, `mcycle`, `mcycleh`, `minstret` | 8.1, Check Your… | <TrapChoreographyDiagram /> |
| **Sec 7: 7. Custom Neural Multiply-Accumulate Extension** | `L488..L546` (59, 8.8%) | — | — | — |
| ↳ `7.1` Fixed-Point Q15 Quantization and BRAM Budget | `L492..L500` (9, 1.3%) | Multi-Layer Perceptron, MLP, Q15 fixed-point, `srai` | — | — |
| ↳ `7.2` Saturating Clamping and Dual-Lane Datapath | `L501..L546` (46, 6.8%) | Apex Neural Multiply-Accumulate, Twin 16-Bit Lanes Inside `18x18` DSP Slices, Digital Signal Processing, `brain`, `sat32`, `s16`, `unpack_i16_pair` | 8.1, 8.2, Key Ideas, First-Step… | <XapexMacDatapath /> |
| **Sec 8: 8. Unified Decoding and Lockstep Verification** | `L547..L586` (40, 5.9%) | — | — | — |
| ↳ `8.1` Deterministic Decode and Pre-Fetch Priority | `L551..L560` (10, 1.5%) | `mac_acc` | 8.2, Key Ideas | — |
| ↳ `8.2` StepTrace Observability Tradeoff | `L561..L586` (26, 3.9%) | `StepTrace`, `next_pc`, `mtvec`, `rd_val` | Key Ideas, Check Your… | <OracleStepTracer /> |
| **Key Ideas: Key Ideas** | `L587..L597` (11, 1.6%) | Program before hardware, Modular two's-complement unity, Stationary decoding columns, `rem` | Check Your… | — |
| **Check Your…: Check Your Understanding** | `L598..L608` (11, 1.6%) | `hi1`, `hi2`, `mscratch` | — | — |
| **Derivations: Derivations** | `L609..L673` (65, 9.7%) | — | — | — |
| ↳ `Bijection…` Bijection Uniqueness of Unsigned Numbers | `L613..L618` (6, 0.9%) | — | Power-of-Two… | — |
| ↳ `Telescoping Column…` Telescoping Column Carry Sum | `L619..L627` (9, 1.3%) | — | — | — |
| ↳ `Modular Congruence…` Modular Congruence Preservation and Unique-in-Window Lemma | `L628..L637` (10, 1.5%) | — | — | — |
| ↳ `Exactness Bounds…` Exactness Bounds for Sign-Agnostic Left Shifts | `L638..L649` (12, 1.8%) | — | — | — |
| ↳ `Correctness of…` Correctness of Bitwise Sign Extension | `L650..L655` (6, 0.9%) | — | — | — |
| ↳ `Upper-Half Product…` Upper-Half Product Bounds | `L656..L662` (7, 1.0%) | — | — | — |
| ↳ `Power-of-Two…` Power-of-Two Address Prefix Equivalence | `L663..L668` (6, 0.9%) | — | — | — |
| ↳ `First-Step…` First-Step Saturation and Accumulation Order | `L669..L673` (5, 0.7%) | — | — | — |

## Chapter 3 Arithmetic Datapath and Register File (`systems/brain/chapters/03_arithmetic_datapath_and_register_file.md`, 444 lines)

| Section | Lines (% Ch.) | Newly Defined Terms & Symbols | First Later Consumers | Visuals |
| :--- | :--- | :--- | :--- | :--- |
| **Sec 1: 1. Binary Adders and FPGA Carry-Chain Mapping** | `L31..L154` (124, 27.9%) | — | — | — |
| ↳ `1.1` Half Adders and Full Adders | `L36..L71` (36, 8.1%) | half adder, full adder | 1.2 | <HalfFullAdderDiagram /> |
| ↳ `1.2` Ripple-Carry and Hierarchical Lookahead Adders | `L72..L126` (55, 12.4%) | ripple-carry adder, Carry Generate ($G_i = a_i \land b_i$), Carry Propagate ($P_i = a_i \oplus b_i$) | 1.3, Key Ideas, Check Your… | <RippleCarryVisualizer />, <CarryLookaheadTreeVisualizer /> |
| ↳ `1.3` Mapping Adders onto Gowin FPGA Logic Tiles | `L127..L154` (28, 6.3%) | 2 bits per CLS, Switch-Matrix Operand Delivery, Per-Bit LUT4 (`P_i` and `G_i`), `CLS0`, `CLS2`, `Reg0`, `Reg1` | — | <FpgaCarryChainVisualizer /> |
| **Sec 2: 2. Unified Subtraction and Comparisons** | `L155..L220` (66, 14.9%) | — | — | — |
| ↳ `2.1` Shared Adder and Subtractor Datapath | `L160..L171` (12, 2.7%) | `is_sub`, `ADD`, `SUB`, `SLT` | 2.2, 2.3, 3.3, 3.4 | <AdderSubtractorMuxDiagram /> |
| ↳ `2.2` Unsigned Comparison from Carry Out | `L172..L188` (17, 3.8%) | No Borrow ($a \ge b$), Borrow Required ($a < b$), `carry_out` | 2.3, 3.3, 5.1, Key Ideas | <UnsignedBorrowThresholdDiagram /> |
| ↳ `2.3` Signed Comparison and Overflow Correction | `L189..L220` (32, 7.2%) | signed overflow flag, Takeaway, `adder_subtractor`, `sum`, `lt_signed`, `lt_unsigned` | 3.3, 3.4, 4.1, 4.2 | <AluComparatorDiagram /> |
| **Sec 3: 3. Logarithmic Barrel Shifter and Complete ALU** | `L221..L315` (95, 21.4%) | — | — | — |
| ↳ `3.1` Five-Stage Binary Multiplexer Cascade | `L226..L242` (17, 3.8%) | `SLL`, `SRL`, `SRA`, `shamt` | 3.2, 3.3, Key Ideas, Check Your… | <BarrelShifterCascadeDiagram /> |
| ↳ `3.2` Shared Shifter with Bit Reversal | `L243..L263` (21, 4.7%) | `is_left`, `always_comb`, `barrel_shifter` | 3.4, 4.1, Key Ideas, Check Your… | <BarrelShifterVisualizer /> |
| ↳ `3.3` Four-Bit Operation Encoding and Multiplexer | `L264..L300` (37, 8.3%) | `result`, `zero`, `funct3`, `alt` | 3.4, 4.1, 4.2, 5.2 | <AluDatapathExplorer /> |
| ↳ `3.4` Verilator Simulation and Oracle Lockstep | `L301..L315` (15, 3.4%) | Cocotb, `Makefile`, `oracle_alu_eval`, `expected_alu`, `OP_TO_RV32I` | 5.2 | — |
| **Sec 4: 4. Dual-Port Register File and FPGA Memory Synthesis** | `L316..L372` (57, 12.8%) | — | — | — |
| ↳ `4.1` Dual-Port Read, Clocked Write, and Hardwired Zero | `L321..L340` (20, 4.5%) | read-before-write, `rs1`, `rs2`, `rdata1`, `rdata2` | 4.2, 5.2, Key Ideas, Check Your… | <RegfileExplorer /> |
| ↳ `4.2` FPGA Lookup-Table RAM vs. Flip-Flop Arrays | `L341..L372` (32, 7.2%) | `rst_n`, `RAM16SDP4`, `always_ff`, `synth_gowin` | 5.2, Key Ideas, Check Your… | mermaid:L355 |
| **Sec 5: 5. Immediate Bit-Slice Wiring and Sequential Verification** | `L373..L423` (51, 11.5%) | — | — | — |
| ↳ `5.1` Wiring Five RISC-V Immediate Formats in Hardware | `L378..L404` (27, 6.1%) | `LOAD`, `JALR`, `STORE`, `BRANCH` | 5.2, Key Ideas, Check Your… | <ImmediateWireRouter /> |
| ↳ `5.2` Clocked Testbench and Oracle Lockstep Verification | `L405..L423` (19, 4.3%) | pre-edge, post-edge, Hardwired Zero & Register Isolation, `Clock`, `x31`, `Oracle._jump_to`, `JAL` | Key Ideas | — |
| **Key Ideas: Key Ideas** | `L424..L434` (11, 2.5%) | Why FPGAs ship carry spines, One 33-bit adder/subtractor, Mirror-reversible barrel shifter, `case` | Check Your… | — |
| **Check Your…: Check Your Understanding** | `L435..L444` (10, 2.3%) | — | — | — |

## Chapter 4 Clock Domains and Serial Framing (`systems/brain/chapters/04_clock_domains_and_serial_framing.md`, 324 lines)

| Section | Lines (% Ch.) | Newly Defined Terms & Symbols | First Later Consumers | Visuals |
| :--- | :--- | :--- | :--- | :--- |
| **Sec 1: 1. Metastability and Asynchronous Inputs** | `L21..L83` (63, 19.4%) | — | — | — |
| ↳ `1.1` What Happens Inside an Undecided Flip-Flop | `L26..L54` (29, 9.0%) | metastability, decision threshold, regeneration time constant, `Q_m` | 1.2, 2.1, Key Ideas | <MetastableHillDiagram /> |
| ↳ `1.2` Quantifying Mean Time Between Failures | `L55..L83` (29, 9.0%) | Mean Time Between Failures, Takeaway | 2.2, 3.3, 4.2, 5.2 | <MetastabilityExplorer /> |
| **Sec 2: 2. Two-Stage Synchronizers and Clean Reset Bridges** | `L84..L127` (44, 13.6%) | — | — | — |
| ↳ `2.1` The Two-Flip-Flop Data Synchronizer | `L89..L106` (18, 5.6%) | Zero inter-stage combinational logic, Physical packing attributes, single-bit, `cdc_sync`, `STAGES`, `RESET_VAL`, `rx_pin` | 2.2, 5.1, 5.2, Key Ideas | <SynchronizerTopologyDiagram /> |
| ↳ `2.2` Asynchronous Assert and Synchronous Reset Release | `L107..L127` (21, 6.5%) | reset assertion, reset recovery, `rst_n`, `sync_pipe`, `sync_rst_n`, `SYNCASYNCNET` | 5.2, Key Ideas, Check Your… | <ResetBridgeTimingDiagram /> |
| **Sec 3: 3. Serial Framing and Fractional Oversampling** | `L128..L215` (88, 27.2%) | — | — | — |
| ↳ `3.1` The 8N1 Serial Frame Contract | `L134..L150` (17, 5.2%) | — | 4.2 | <UartFrameExplorer /> |
| ↳ `3.2` Why 16x Oversampling and Clock-Drift Bounds Matter | `L151..L180` (30, 9.3%) | 16x oversampling, Start-edge glitch rejection, Center-bit alignment | 3.3, 5.2, Key Ideas, Check Your… | <OversamplingDriftVisualizer /> |
| ↳ `3.3` Exact Fractional Bresenham Oversampling | `L181..L215` (35, 10.8%) | zero cumulative bit-rate error, `CLK_HZ`, `BAUDDIV`, `rx_bresenham_tick`, `rx_os_acc` | 4.2, 5.1, 5.2, Key Ideas | — |
| **Sec 4: 4. Circular Byte Queues and Serial Controller** | `L216..L266` (51, 15.7%) | — | — | — |
| ↳ `4.1` Circular FIFO Pointers, Occupancy Count, and Synthesis | `L221..L241` (21, 6.5%) | `mem`, `wr_ptr`, `rd_ptr`, `count` | 4.2, 5.2, Key Ideas | <CircularFifoVisualizer /> |
| ↳ `4.2` Full-Duplex TX/RX State Machines and MMIO Contract | `L242..L266` (25, 7.7%) | `uart_tx`, `uart_rx`, `uart`, `always_ff` | 5.2, Check Your… | <UartFsmDiagram /> |
| **Sec 5: 5. Standalone FPGA Wrapper and Simulation Verification** | `L267..L299` (33, 10.2%) | — | — | — |
| ↳ `5.1` The 27 MHz Tang Primer 20K Echo Wrapper | `L271..L281` (11, 3.4%) | `uart_echo_top`, `rst_n_async`, `echo_mmio_drive`, `uart_bus_addr` | 5.2, Check Your… | — |
| ↳ `5.2` Cocotb Simulation and Gowin Synthesis Audit | `L282..L299` (18, 5.6%) | CDC and Reset Bridge, Oracle MMIO Parity, 115,200 and 2 Mbps Loopback, `Oracle`, `STATUS`, `RXDATA`, `rx_overrun` | Check Your… | — |
| **Key Ideas: Key Ideas** | `L300..L310` (11, 3.4%) | Exponential metastability escape, Back-to-back 2-FF isolation, Async assert, sync reset release | — | — |
| **Check Your…: Check Your Understanding** | `L311..L324` (14, 4.3%) | `RX_IDLE` | — | — |
