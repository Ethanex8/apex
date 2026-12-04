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
| ↳ `2.3` Binary Addition and Carry Propagation | `L121..L131` (11, 1.6%) | Binary addition, carry-out, No Carry ($t_i \in \{0, 1\}$) | 2.5, 2.6, Check Your…, Telescoping Column… | — |
| ↳ `2.4` Modular Rings and Congruence | `L132..L156` (25, 3.7%) | Euclidean division, residue class, modular ring | 2.6, 4.1, Modular Congruence… | <UnsignedClockRing /> |
| ↳ `2.5` Two's Complement Signed Integers | `L157..L174` (18, 2.7%) | sign-magnitude, Two's complement, Most Significant Bit, `u32` | 2.6, 4.1, 4.4, 4.5 | <ModularRingAdder /> |
| ↳ `2.6` Unified Addition, Negation, and Subtraction | `L175..L197` (23, 3.4%) | Shared Add and Subtract, Negation and Subtraction via Invert-Plus-One | Check Your… | — |
| ↳ `2.7` Sign-Agnostic Left-Shift Scaling | `L198..L205` (8, 1.2%) | left shift, Takeaway | 3.3, 4.5, 5.3, 6.2 | — |
| **Sec 3: 3. Registers, ABI Conventions, and Encoding** | `L206..L280` (75, 11.1%) | — | — | — |
| ↳ `3.1` Program Counter, Hardwired Zero, and ABI Roles | `L210..L230` (21, 3.1%) | Application Binary Interface, ABI, Return address, `Oracle`, `Oracle._set_reg`, `zero`, `x10` | 3.3, 4.1, 4.2, 4.5 | — |
| ↳ `3.2` Bitfield Layouts and Offset Reach | `L231..L256` (26, 3.9%) | RV32I, RV32M, Zicsr, `insn`, `opcode`, `funct3`, `funct7` | 3.3, 4.1, 4.4, 4.5 | <RiscvFormatMatrix /> |
| ↳ `3.3` Widening Narrow Signed and Unsigned Integers | `L257..L280` (24, 3.6%) | zero extension, sign extension, `sign_extend`, `s32` | 4.1, 4.3, 4.4, 4.5 | <SignExtensionWidener /> |
| **Sec 4: 4. Integer Arithmetic, Shifts, and Division** | `L281..L382` (102, 15.1%) | — | — | — |
| ↳ `4.1` Base Integer Operations and Pseudoinstructions | `L285..L303` (19, 2.8%) | Arithmetic Logic Unit, ALU, `op2_u`, `rs2_u`, `shamt`, `sll` | 4.5 | — |
| ↳ `4.2` Right Shifts and Integer Floor Division | `L304..L323` (20, 3.0%) | Logical right shift, arithmetic right shift, floor division, `srl`, `sra` | 4.5, Key Ideas, Check Your… | <RightShiftComparator /> |
| ↳ `4.3` Equality and Ordered Comparisons | `L324..L333` (10, 1.5%) | ordered comparisons, `UINT32_MAX` | 4.5, Power-of-Two… | — |
| ↳ `4.4` Full 32-Bit Constant Construction | `L334..L354` (21, 3.1%) | Load Upper Immediate, Add Upper Immediate to PC, When `Bit 11 == 0` (`0x1234_5123`), `lui`, `addi`, `auipc`, `cur_pc` | 4.5, 6.1, 6.2, 7.2 | — |
| ↳ `4.5` Full 64-Bit Multiplication and Truncating Division | `L355..L382` (28, 4.2%) | truncating division, `mul`, `mulh`, `mulhsu`, `mulhu` | Key Ideas, Check Your…, Upper-Half Product… | — |
| **Sec 5: 5. Memory Map, Alignment, and MMIO Devices** | `L383..L432` (50, 7.4%) | — | — | — |
| ↳ `5.1` Load, Store, and Address Decoding | `L387..L402` (16, 2.4%) | Read-Only Memory, ROM, Block RAM, `lbu`, `lhu`, `UART0` | 5.2, 5.3, Key Ideas | <MemoryMapDiagram /> |
| ↳ `5.2` Natural Alignment and Little-Endian Storage | `L403..L418` (16, 2.4%) | natural alignment, little-endian, `Oracle._exec_load`, `_exec_store`, `bus.read`, `bus.write` | 5.3, 6.1, 8.1, 8.2 | <LittleEndianByteLanes /> |
| ↳ `5.3` Monotonic Timer and Serial Console | `L419..L432` (14, 2.1%) | rollover tear, `Clint`, `mtime`, `mtimecmp`, `rx_fifo` | 6.2, 8.1, Key Ideas, Check Your… | — |
| **Sec 6: 6. Control Flow, System Registers, and Traps** | `L433..L488` (56, 8.3%) | — | — | — |
| ↳ `6.1` Conditional Branches and Subroutine Jumps | `L437..L450` (14, 2.1%) | `beq`, `blt`, `bge`, `bltu` | 8.2 | — |
| ↳ `6.2` Control Registers and Atomic Trap Choreography | `L451..L488` (38, 5.6%) | Control and Status Registers, CSRs, Machine mode, `misa`, `mcycle`, `mcycleh`, `minstret` | 8.1, Check Your… | <TrapChoreographyDiagram /> |
| **Sec 7: 7. Custom Neural Multiply-Accumulate Extension** | `L489..L547` (59, 8.8%) | — | — | — |
| ↳ `7.1` Fixed-Point Q15 Quantization and BRAM Budget | `L493..L501` (9, 1.3%) | Multi-Layer Perceptron, MLP, Q15 fixed-point, `srai` | — | — |
| ↳ `7.2` Saturating Clamping and Dual-Lane Datapath | `L502..L547` (46, 6.8%) | Apex Neural Multiply-Accumulate, Twin 16-Bit Lanes Inside `18x18` DSP Slices, Digital Signal Processing, `brain`, `sat32`, `s16`, `unpack_i16_pair` | 8.1, 8.2, Key Ideas, First-Step… | <XapexMacDatapath /> |
| **Sec 8: 8. Unified Decoding and Lockstep Verification** | `L548..L587` (40, 5.9%) | — | — | — |
| ↳ `8.1` Deterministic Decode and Pre-Fetch Priority | `L552..L561` (10, 1.5%) | `mac_acc` | 8.2, Key Ideas | — |
| ↳ `8.2` StepTrace Observability Tradeoff | `L562..L587` (26, 3.9%) | `StepTrace`, `next_pc`, `mtvec`, `rd_val` | Key Ideas, Check Your… | <OracleStepTracer /> |
| **Key Ideas: Key Ideas** | `L588..L598` (11, 1.6%) | Program before hardware, Modular two's-complement unity, Stationary decoding columns, `rem` | Check Your… | — |
| **Check Your…: Check Your Understanding** | `L599..L609` (11, 1.6%) | `hi1`, `hi2`, `mscratch` | — | — |
| **Derivations: Derivations** | `L610..L674` (65, 9.6%) | — | — | — |
| ↳ `Bijection…` Bijection Uniqueness of Unsigned Numbers | `L614..L619` (6, 0.9%) | — | Power-of-Two… | — |
| ↳ `Telescoping Column…` Telescoping Column Carry Sum | `L620..L628` (9, 1.3%) | — | — | — |
| ↳ `Modular Congruence…` Modular Congruence Preservation and Unique-in-Window Lemma | `L629..L638` (10, 1.5%) | — | — | — |
| ↳ `Exactness Bounds…` Exactness Bounds for Sign-Agnostic Left Shifts | `L639..L650` (12, 1.8%) | — | — | — |
| ↳ `Correctness of…` Correctness of Bitwise Sign Extension | `L651..L656` (6, 0.9%) | — | — | — |
| ↳ `Upper-Half Product…` Upper-Half Product Bounds | `L657..L663` (7, 1.0%) | — | — | — |
| ↳ `Power-of-Two…` Power-of-Two Address Prefix Equivalence | `L664..L669` (6, 0.9%) | — | — | — |
| ↳ `First-Step…` First-Step Saturation and Accumulation Order | `L670..L674` (5, 0.7%) | — | — | — |

## Chapter 2 Combinational and Sequential Logic (`systems/brain/chapters/02_combinational_and_sequential_logic.md`, 659 lines)

| Section | Lines (% Ch.) | Newly Defined Terms & Symbols | First Later Consumers | Visuals |
| :--- | :--- | :--- | :--- | :--- |
| **Sec 1: 1. Stateless Combinational Circuits** | `L31..L88` (58, 8.8%) | — | — | — |
| ↳ `1.1` Switches, Transistors, and CMOS Gates | `L37..L69` (33, 5.0%) | combinational circuit, Metal-Oxide-Semiconductor Field-Effect Transistor, MOSFET, `NOT`, `NAND`, `NOR` | 1.2, 2.1, 2.3, 5.1 | <CmosGateVisualizer /> |
| ↳ `1.2` Fan-In Scaling and Critical Paths | `L70..L88` (19, 2.9%) | propagation delay, critical path, CMOS inverting stage | 3.2, 5.2, 7.2, 9.1 | <MuxCriticalPathDiagram /> |
| **Sec 2: 2. Programmable FPGA Architecture and Combinational RTL** | `L89..L209` (121, 18.4%) | — | — | — |
| ↳ `2.1` Configuration SRAM and Lookup Tables | `L95..L119` (25, 3.8%) | Application-Specific Integrated Circuits, ASICs, Static Random-Access Memory, `XOR`, `MUX`, `MUX2_LUT5`, `MUX2_LUT8` | 2.2, 2.4, 2.5, 3.1 | <FpgaLutVisualizer /> |
| ↳ `2.2` Configurable Logic Tile Anatomy | `L120..L137` (18, 2.7%) | Configurable Logic Tile, Configurable Function Unit, CFU, `CLS0`, `CLS3`, `CLS2`, `CIN` | 3.4 | <FpgaLogicTileDiagram /> |
| ↳ `2.3` Programmable Interconnect and Switch Matrices | `L138..L155` (18, 2.7%) | routing tracks, Connection Box, CB, `West` | 2.4, 2.5, Key Ideas | <FpgaSwitchMatrixDiagram /> |
| ↳ `2.4` Whole-Chip Floorplan and Hardened Resources | `L156..L179` (24, 3.6%) | Programmable Tile Grid, 46 Hardened Block SRAMs (BSRAM), 48 Hardened 18x18 DSP Multipliers, `mac`, `clk`, `brain` | 2.5, 4.3, 5.2, 6.1 | <FpgaFabricMatrixDiagram /> |
| ↳ `2.5` Combinational SystemVerilog and FPGA Compilation | `L180..L209` (30, 4.6%) | SystemVerilog, continuous assignment, inferred latch, `logic`, `assign`, `always_comb`, `case` | 3.2, 3.4, 4.1, 4.3 | — |
| **Sec 3: 3. Binary Adders and Carry Propagation** | `L210..L322` (113, 17.1%) | — | — | — |
| ↳ `3.1` Half Adders and Full Adders | `L215..L241` (27, 4.1%) | half adder, full adder | 3.2 | <HalfFullAdderDiagram /> |
| ↳ `3.2` Ripple-Carry Delay Scaling | `L242..L252` (11, 1.7%) | ripple-carry adder | — | <RippleCarryVisualizer /> |
| ↳ `3.3` Why Carry Lookahead Beats Ripple on Custom Silicon | `L253..L298` (46, 7.0%) | Carry Generate ($G_i = a_i \land b_i$), Carry Propagate ($P_i = a_i \oplus b_i$), Carry Kill ($G_i = P_i = 0$) | 3.4, Key Ideas, Check Your… | <CarryLookaheadTreeVisualizer /> |
| ↳ `3.4` Dedicated Carry Chains on FPGA Fabric | `L299..L322` (24, 3.6%) | Yosys, Gowin carry slices, place-and-route | 6.2, 8.2, Check Your… | <FpgaCarryChainVisualizer /> |
| **Sec 4: 4. Unified Subtraction and Comparisons** | `L323..L388` (66, 10.0%) | — | — | — |
| ↳ `4.1` Shared Adder and Subtractor Datapath | `L328..L339` (12, 1.8%) | `is_sub`, `ADD`, `SUB`, `SLT` | 4.2, 4.3, 6.1, 6.2 | <AdderSubtractorMuxDiagram /> |
| ↳ `4.2` Unsigned Comparison from Carry Out | `L340..L356` (17, 2.6%) | No Borrow ($a \ge b$), Borrow Required ($a < b$), `carry_out` | 4.3, 6.1, 9.1, Key Ideas | <UnsignedBorrowThresholdDiagram /> |
| ↳ `4.3` Signed Comparison and Overflow Correction | `L357..L388` (32, 4.9%) | signed overflow flag, `adder_subtractor`, `sum`, `lt_signed`, `lt_unsigned` | 6.1, 6.2, 8.1, Key Ideas | <AluComparatorDiagram /> |
| **Sec 5: 5. Logarithmic Barrel Shifter** | `L389..L431` (43, 6.5%) | — | — | — |
| ↳ `5.1` Five-Stage Binary Multiplexer Cascade | `L394..L408` (15, 2.3%) | `shamt`, `fill_bit`, `SRL`, `SRA` | 5.2, 6.1 | <BarrelShifterCascadeDiagram /> |
| ↳ `5.2` Shared Shifter with Bit Reversal | `L409..L431` (23, 3.5%) | `is_left`, `SLL`, `barrel_shifter` | 6.2, Key Ideas, Check Your… | <BarrelShifterVisualizer /> |
| **Sec 6: 6. Complete ALU Integration and Verification** | `L432..L486` (55, 8.3%) | — | — | — |
| ↳ `6.1` Four-Bit Operation Encoding and Multiplexer | `L437..L468` (32, 4.9%) | `funct3`, `alt`, `SLLI`, `SRLI` | 6.2 | <AluDatapathExplorer /> |
| ↳ `6.2` Verilator Simulation and Oracle Lockstep | `L469..L486` (18, 2.7%) | Verilator, Cocotb, `Makefile`, `oracle_alu_eval`, `zero`, `expected_alu` | 7.3, 8.1, 8.2, 9.2 | — |
| **Sec 7: 7. Clocked Storage and Setup/Hold Timing** | `L487..L541` (55, 8.3%) | — | — | — |
| ↳ `7.1` From Latches to Edge-Triggered Flip-Flops | `L492..L504` (13, 2.0%) | D latch, level-sensitive, master | 7.3, 8.2 | <LatchVsFlipFlopDiagram /> |
| ↳ `7.2` Clock Period, Setup, and Hold Windows | `L505..L525` (21, 3.2%) | contamination clock-to-Q delay, propagation clock-to-Q delay, contamination delay, `T_clk`, `t_pd`, `t_cd` | — | <ClockTimingBudgetVisualizer /> |
| ↳ `7.3` Non-Blocking Sequential Assignment in SystemVerilog | `L526..L541` (16, 2.4%) | non-blocking assignment, `always_ff` | 8.1, 8.2, 9.2, Key Ideas | — |
| **Sec 8: 8. Dual-Port Register File and FPGA Memory Synthesis** | `L542..L584` (43, 6.5%) | — | — | — |
| ↳ `8.1` Dual-Port Read, Clocked Write, and Hardwired Zero | `L547..L566` (20, 3.0%) | read-before-write, `rs1`, `rs2`, `rdata1`, `rdata2` | 8.2, 9.2, Key Ideas, Check Your… | <RegfileExplorer /> |
| ↳ `8.2` FPGA Lookup-Table RAM vs. Flip-Flop Arrays | `L567..L584` (18, 2.7%) | distributed LUT-RAM, `rst_n`, `RAM16SDP4`, `synth_gowin`, `MUX2_LUT7` | 9.2, Key Ideas, Check Your… | — |
| **Sec 9: 9. Immediate Bit-Slice Wiring and Sequential Verification** | `L585..L635` (51, 7.7%) | — | — | — |
| ↳ `9.1` Wiring Five RISC-V Immediate Formats in Hardware | `L590..L616` (27, 4.1%) | `LOAD`, `JALR`, `STORE`, `BRANCH` | 9.2 | <ImmediateWireRouter /> |
| ↳ `9.2` Clocked Testbench and Oracle Lockstep Verification | `L617..L635` (19, 2.9%) | pre-edge, post-edge, Hardwired Zero & Register Isolation, `Clock`, `x31`, `Oracle`, `Oracle._jump_to` | Key Ideas, Check Your… | — |
| **Key Ideas: Key Ideas** | `L636..L649` (14, 2.1%) | Lumped $RC$ fan-in limits, FPGA LUT4 MUX trees, Switch-matrix $RC$ routing dominance | — | — |
| **Check Your…: Check Your Understanding** | `L650..L659` (10, 1.5%) | — | — | — |

## Chapter 3 Clock Domains and Serial Framing (`systems/brain/chapters/03_clock_domains_and_serial_framing.md`, 324 lines)

| Section | Lines (% Ch.) | Newly Defined Terms & Symbols | First Later Consumers | Visuals |
| :--- | :--- | :--- | :--- | :--- |
| **Sec 1: 1. Metastability and Asynchronous Inputs** | `L21..L83` (63, 19.4%) | — | — | — |
| ↳ `1.1` What Happens Inside an Undecided Flip-Flop | `L26..L54` (29, 9.0%) | metastability, decision threshold, regeneration time constant | 1.2, 2.1, Key Ideas | <MetastableHillDiagram /> |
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
| ↳ `4.2` Full-Duplex TX/RX State Machines and MMIO Contract | `L242..L266` (25, 7.7%) | `uart_tx`, `uart_rx`, `uart`, `TX_IDLE` | 5.2, Check Your… | <UartFsmDiagram /> |
| **Sec 5: 5. Standalone FPGA Wrapper and Simulation Verification** | `L267..L299` (33, 10.2%) | — | — | — |
| ↳ `5.1` The 27 MHz Tang Primer 20K Echo Wrapper | `L271..L281` (11, 3.4%) | `uart_echo_top`, `rst_n_async`, `echo_mmio_drive`, `uart_bus_addr` | 5.2, Check Your… | — |
| ↳ `5.2` Cocotb Simulation and Gowin Synthesis Audit | `L282..L299` (18, 5.6%) | CDC and Reset Bridge, Oracle MMIO Parity, 115,200 and 2 Mbps Loopback, `Oracle`, `STATUS`, `RXDATA`, `rx_overrun` | Check Your… | — |
| **Key Ideas: Key Ideas** | `L300..L310` (11, 3.4%) | Exponential metastability escape, Back-to-back 2-FF isolation, Async assert, sync reset release | — | — |
| **Check Your…: Check Your Understanding** | `L311..L324` (14, 4.3%) | `RX_IDLE` | — | — |
