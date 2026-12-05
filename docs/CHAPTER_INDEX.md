# Apex Textbook Chapter Index

Compact, auto-generated structural and dependency map (`scripts/build.py`) in book order for reviewers and readers.

## Chapter 1 Instruction Set Architecture (`systems/brain/chapters/01_isa_and_binary_arithmetic.md`, 334 lines)

| Section | Lines (% Ch.) | Newly Defined Terms & Symbols | First Later Consumers | Visuals |
| :--- | :--- | :--- | :--- | :--- |
| **Sec 1: 1. Golden Oracle and Lockstep Contract** | `L13..L60` (48, 14.4%) | — | — | — |
| ↳ `1.1` Running a Live Array-Sum Loop | `L18..L38` (21, 6.3%) | Program Counter, PC, `brain`, `x31`, `rs1`, `rs2` | 1.2, 2.1, 2.2, 3.1 | <CpuLoopDiagram /> |
| ↳ `1.2` Architectural Boundary and Lockstep Verification | `L39..L60` (22, 6.6%) | Instruction Set Architecture, ISA, Architectural State, `mac_acc` | 3.3, 5.1, 5.2, 6.1 | mermaid:L48 |
| **Sec 2: 2. Encoding and Python-vs.-Hardware Traps** | `L61..L140` (80, 24.0%) | — | — | — |
| ↳ `2.1` Hardwired Zero, ABI Roles, and Stationary Bitfields | `L66..L98` (33, 9.9%) | Application Binary Interface, ABI, RV32I, `Oracle`, `Oracle._set_reg`, `zero`, `s11` | 2.2, 3.1, 3.2, 3.3 | <RiscvFormatMatrix /> |
| ↳ `2.2` Four Python-vs.-Hardware Oracle Traps | `L99..L140` (42, 12.6%) | Takeaway, `u32`, `sign_extend`, `s32`, `lui` | 3.3, 4.1, 4.2, 5.2 | — |
| **Sec 3: 3. Memory Map, Alignment, and MMIO Devices** | `L141..L187` (47, 14.1%) | — | — | — |
| ↳ `3.1` Prefix-Decoded Address Regions | `L145..L156` (12, 3.6%) | Memory-Mapped Input/Output, MMIO, Core-Local Interruptor, `lbu`, `lhu`, `UART0` | 3.2, 3.3 | <MemoryMapDiagram /> |
| ↳ `3.2` Alignment-Before-Bus-Fault Priority and Sparse Backing | `L157..L172` (16, 4.8%) | natural alignment, little-endian, `Oracle._exec_load`, `_exec_store`, `bus.read`, `bus.write` | 3.3, 4.1, 4.2, 6.1 | <LittleEndianByteLanes /> |
| ↳ `3.3` Lock-Free 64-Bit Timer Reads and Glitch-Free Alarms | `L173..L187` (15, 4.5%) | Tear-Free `mtime` Reads, Glitch-Free `mtimecmp` Writes, `Clint`, `mtime`, `mtimecmp`, `rx_fifo` | 4.2, 6.1, Key Ideas | — |
| **Sec 4: 4. Control Flow, CSRs, and Atomic Traps** | `L188..L232` (45, 13.5%) | — | — | — |
| ↳ `4.1` Branches and Indirect Jump Ordering | `L192..L198` (7, 2.1%) | `beq`, `bne`, `blt`, `bge` | 4.2, 5.2, 6.2 | — |
| ↳ `4.2` Machine-Mode CSRs and Atomic Trap Choreography | `L199..L232` (34, 10.2%) | Control and Status Registers, CSRs, Machine mode, `misa`, `mcycle`, `mcycleh`, `minstret` | 6.1 | <TrapChoreographyDiagram /> |
| **Sec 5: 5. Custom Xapex Neural Multiply-Accumulate Extension** | `L233..L285` (53, 15.9%) | — | — | — |
| ↳ `5.1` Q15 Weight Budget and Silicon Constraints | `L237..L255` (19, 5.7%) | Multi-Layer Perceptron, MLP, Q15 fixed-point, `opcode`, `sat32`, `s16`, `unpack_i16_pair` | 5.2, 6.1 | — |
| ↳ `5.2` Four Xapex Instructions and Kernel Speedup | `L256..L285` (30, 9.0%) | `funct3`, `mac`, `clr` | 6.2, Key Ideas | <XapexMacDatapath /> |
| **Sec 6: 6. Unified Decoding and Lockstep Verification** | `L286..L324` (39, 11.7%) | — | — | — |
| ↳ `6.1` Pre-Fetch Arbitration and Decode Partition | `L290..L299` (10, 3.0%) | — | — | — |
| ↳ `6.2` StepTrace Observability Tradeoff | `L300..L324` (25, 7.5%) | `StepTrace`, `insn`, `next_pc`, `mtvec` | Key Ideas | <OracleStepTracer /> |
| **Key Ideas: Key Ideas** | `L325..L334` (10, 3.0%) | Golden software oracle first, Four Python-vs.-hardware traps, Prefix-decoded SoC bus and CLINT races, `sltiu`, `div`, `rem`, `mepc` | — | — |

## Chapter 2 Arithmetic Datapath and Register File (`systems/brain/chapters/02_arithmetic_datapath_and_register_file.md`, 277 lines)

| Section | Lines (% Ch.) | Newly Defined Terms & Symbols | First Later Consumers | Visuals |
| :--- | :--- | :--- | :--- | :--- |
| **Sec 1: 1. Gowin FPGA Carry-Chain Adder Architecture** | `L13..L44` (32, 11.6%) | 2 adder bits per CLS, Operand Entry, Local LUT4 Propagate and Generate, `CLS0`, `CLS2`, `LUT4_0`, `LUT4_1` | 4.2 | <FpgaCarryChainVisualizer /> |
| **Sec 2: 2. Unified 33-Bit Subtraction and Comparisons** | `L45..L106` (62, 22.4%) | — | — | — |
| ↳ `2.1` Shared Adder and Subtractor Datapath | `L50..L59` (10, 3.6%) | `is_sub`, `ADD`, `SUB`, `SLT` | 2.2, 2.3, 3.2, 3.3 | <AdderSubtractorMuxDiagram /> |
| ↳ `2.2` Unsigned Comparison from Carry Out | `L60..L76` (17, 6.1%) | No Borrow ($a \ge b$), Borrow Required ($a < b$), `carry_out` | 2.3, 3.2, Key Ideas | <UnsignedBorrowThresholdDiagram /> |
| ↳ `2.3` Signed Comparison and Overflow Correction | `L77..L106` (30, 10.8%) | signed overflow flag, Takeaway, `adder_subtractor`, `sum`, `lt_signed`, `lt_unsigned` | 3.2, 3.3, 4.2, 5.2 | <AluComparatorDiagram /> |
| **Sec 3: 3. Mirror-Reversible Barrel Shifter and Complete ALU** | `L107..L177` (71, 25.6%) | — | — | — |
| ↳ `3.1` Shared Right-Shift Cascade with Bit Reversal | `L111..L130` (20, 7.2%) | `SRL`, `SRA`, `SLL`, `always_comb` | 3.3, 4.1, Key Ideas | <BarrelShifterVisualizer /> |
| ↳ `3.2` Four-Bit Operation Encoding and Latch-Free Result Mux | `L131..L164` (34, 12.3%) | `result`, `zero`, `funct3`, `ALU_ADD` | 3.3, 4.1, 4.2, 5.1 | <AluDatapathExplorer /> |
| ↳ `3.3` Verilator Simulation and Oracle Lockstep | `L165..L177` (13, 4.7%) | `Makefile`, `oracle_alu_eval`, `expected_alu`, `Oracle` | 5.2 | — |
| **Sec 4: 4. Dual-Port Register File and LUT-RAM Synthesis** | `L178..L220` (43, 15.5%) | — | — | — |
| ↳ `4.1` Read-Before-Write Isolation and Hardwired Zero | `L182..L199` (18, 6.5%) | omits combinational write-through forwarding, read-before-write, `rs1`, `rs2`, `rdata1`, `rdata2` | 4.2, 5.1, 5.2, Key Ideas | <RegfileExplorer /> |
| ↳ `4.2` Omitting Bulk Reset to Target Duplicated LUT-RAM | `L200..L220` (21, 7.6%) | two duplicated read banks, `rst_n`, `RAM16SDP4`, `always_ff`, `synth_gowin` | 5.2, Key Ideas | <MemoryArrayDiagram /> |
| **Sec 5: 5. Immediate Bit-Slice Wiring and Sequential Verification** | `L221..L267` (47, 17.0%) | — | — | — |
| ↳ `5.1` Zero-Gate Bit-Slice Wiring Across Five Formats | `L225..L248` (24, 8.7%) | `LOAD`, `JALR`, `STORE`, `BRANCH` | 5.2, Key Ideas | <ImmediateWireRouter /> |
| ↳ `5.2` Clocked Testbench and Oracle Lockstep Verification | `L249..L267` (19, 6.9%) | pre-edge, post-edge, Hardwired Zero and Register Isolation, `Clock`, `x31`, `Oracle._jump_to`, `JAL` | Key Ideas | — |
| **Key Ideas: Key Ideas** | `L268..L277` (10, 3.6%) | Hardwired carry spines beat LUT4 lookahead, One 33-bit adder/subtractor, Mirror-reversible barrel shifter, `case` | — | — |

## Chapter 3 Clock Domains and Serial Framing (`systems/brain/chapters/03_clock_domains_and_serial_framing.md`, 296 lines)

| Section | Lines (% Ch.) | Newly Defined Terms & Symbols | First Later Consumers | Visuals |
| :--- | :--- | :--- | :--- | :--- |
| **Sec 1: 1. Metastability and Asynchronous Inputs** | `L18..L80` (63, 21.3%) | — | — | — |
| ↳ `1.1` What Happens Inside an Undecided Flip-Flop | `L29..L53` (25, 8.4%) | metastability, decision threshold, regeneration time constant | 1.2, 2.1, Key Ideas | <MetastableHillDiagram /> |
| ↳ `1.2` Quantifying Mean Time Between Failures | `L54..L80` (27, 9.1%) | Mean Time Between Failures, Takeaway | 2.2, 3.3, 4.2, 5.2 | <MetastabilityExplorer /> |
| **Sec 2: 2. Two-Stage Synchronizers and Clean Reset Bridges** | `L81..L122` (42, 14.2%) | — | — | — |
| ↳ `2.1` The Two-Flip-Flop Data Synchronizer | `L86..L104` (19, 6.4%) | Zero inter-stage combinational logic, Synthesis and CDC attributes, single-bit, `cdc_sync`, `STAGES`, `RESET_VAL`, `rx_pin` | 2.2, 5.1, 5.2, Key Ideas | <SynchronizerTopologyDiagram /> |
| ↳ `2.2` Asynchronous Assert and Synchronous Reset Release | `L105..L122` (18, 6.1%) | reset assertion, reset recovery, `rst_n`, `sync_rst_n`, `SYNCASYNCNET` | 5.2, Key Ideas | <ResetBridgeTimingDiagram /> |
| **Sec 3: 3. Serial Framing and Fractional Oversampling** | `L123..L200` (78, 26.4%) | — | — | — |
| ↳ `3.1` The 8N1 Serial Frame Contract | `L127..L143` (17, 5.7%) | — | 4.2, 5.2 | <UartFrameExplorer /> |
| ↳ `3.2` Why 16x Oversampling and Clock-Drift Bounds Matter | `L144..L167` (24, 8.1%) | 16x oversampling, Start-edge glitch rejection, Center-bit alignment | 3.3, Key Ideas | <OversamplingDriftVisualizer /> |
| ↳ `3.3` Exact Fractional Bresenham Oversampling | `L168..L200` (33, 11.1%) | 0.00% cumulative sub-bit error, `BAUDDIV`, `CLK_HZ`, `rx_bresenham_tick`, `MIN_OS_DIV` | 4.2, 5.1, 5.2, Key Ideas | — |
| **Sec 4: 4. Circular Byte Queues and Serial Controller** | `L201..L249` (49, 16.6%) | — | — | — |
| ↳ `4.1` Circular FIFO Pointers, Same-Cycle Handoff, and Synthesis | `L206..L223` (18, 6.1%) | `mem`, `wr_ptr`, `rd_ptr`, `count` | 4.2, 5.2, Key Ideas | <CircularFifoVisualizer /> |
| ↳ `4.2` Full-Duplex TX/RX State Machines and MMIO Contract | `L224..L249` (26, 8.8%) | `uart_tx`, `uart_rx`, `uart`, `TX_IDLE` | 5.2 | <UartFsmDiagram /> |
| **Sec 5: 5. Standalone FPGA Wrapper and Simulation Verification** | `L250..L281` (32, 10.8%) | — | — | — |
| ↳ `5.1` The 27 MHz Tang Primer 20K Echo Wrapper | `L254..L264` (11, 3.7%) | `uart_echo_top`, `rst_n_async`, `echo_mmio_drive`, `echo_fsm_seq` | 5.2, Key Ideas | — |
| ↳ `5.2` Cocotb Simulation and Gowin Synthesis Audit | `L265..L281` (17, 5.7%) | CDC and Reset Bridge, Oracle MMIO Parity, 115,200 and 2 Mbps Loopback, `Makefile`, `Oracle`, `STATUS`, `RXDATA` | Key Ideas | — |
| **Key Ideas: Key Ideas** | `L282..L296` (15, 5.1%) | Exponential metastability escape, Back-to-back 2-FF isolation, Async assert, sync reset release | — | — |
