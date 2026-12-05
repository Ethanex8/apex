# Chapter 2 Arithmetic Datapath and Register File
<!-- chapter-template: v1 -->

Every millisecond, the quadruped's `brain` processor samples joint sensors, clamps actuator commands, and stabilizes balance inside a 20 ns (50 MHz) clock cycle.
With the RV32IM contract locked inside [`oracle.py`](../sim/oracle.py), we build the core datapath blocks in SystemVerilog—[`alu.sv`](../rtl/core/alu.sv), [`regfile.sv`](../rtl/core/regfile.sv), and [`imm_gen.sv`](../rtl/core/imm_gen.sv)—shaped directly by Gowin GW2A-LV18 FPGA carry spines, bit-reversal shifters, and distributed `RAM16SDP4` LUT-RAM.

::: tip Prerequisites & Canonical Reading
This chapter assumes familiarity with half/full adders, ripple-carry vs. carry-lookahead adders, multiplexers, D flip-flops, and combinational vs. sequential SystemVerilog.
For a refresher on those foundations, see Harris & Harris, *Digital Design and Computer Architecture (RISC-V Edition)*, Ch. 5.2 and Ch. 5.5, plus the [Canonical Reading List](/reading-list).
For Gowin GW2A LUT4, CFU/CLS, `RAM16SDP4`, and switch-matrix delay details referenced below, see [Appendix A](../reference/gw2a_fpga_platform.md).
:::

## 1. Gowin FPGA Carry-Chain Adder Architecture

In custom ASIC silicon, a 32-bit ripple-carry adder suffers $O(N)$ gate depth ($64$ stages), so textbooks build hierarchical 4-way carry-lookahead trees to reach $O(\log_4 N)$ depth ($12$ stages, a $5.3\times$ gate-level speedup).
On our Gowin GW2A FPGA, however, building a LUT4 carry-lookahead tree makes the 32-bit adder *roughly twice as slow* as a linear ripple chain.

The culprit is programmable interconnect.
As [Appendix A](../reference/gw2a_fpga_platform.md#programmable-interconnect-and-switch-matrices) showed, every inter-tile switch-matrix hop adds 0.3–0.6 ns of nMOS $R_{\text{sw}} C_{\text{sw}}$ delay, whereas the GW2A packs hardwired metal carry spines directly across its logic tiles (`CLS0`–`CLS2` inside each CFU).
Writing one concatenated 33-bit addition in SystemVerilog lets Yosys target that dedicated carry hardware automatically:

```systemverilog
assign {cout, sum} = {1'b0, a} + {1'b0, b} + {32'd0, cin};  // Yosys maps onto CFU carry spine
```

Each CFU contains three ALU-capable sections (`CLS0`–`CLS2`), computing **2 adder bits per CLS** (6 bits per CFU) with zero switch-matrix hops between adjacent columns:
- **Operand Entry**: General routing delivers `a` and `b` to all $N$ LUT4s in parallel ($t_{\text{route\_in}}$), while an entry slice injects `CIN[0]`.
- **Local LUT4 Propagate and Generate**: Within each CLS, `LUT4_0` and `LUT4_1` compute $P_i = a_i \oplus b_i$ and $G_i = a_i \land b_i$ in parallel ($t_{\text{LUT}}$).
- **Hardwired Horizontal Carry Spine**: Dedicated 2-to-1 carry multiplexers (`COUT = P_i ? CIN : G_i`) step along fixed intra-CFU and neighbor metal ($t_{\text{carry}}$ per bit).
- **Sum XOR and Exit Slice**: Dedicated Sum XOR gates evaluate `sum[i] = P_i ^ CIN` ($t_{\text{XOR}}$) into bypass `F0/F1` or registers `Reg0/Reg1`, while a top exit slice (`a = 0, b = 0`) exports `COUT[N-1]` ($t_{\text{route\_out}}$).

With each hardwired carry hop $t_{\text{carry}}$ roughly 15 times faster than one switch-matrix hop ($t_{\text{switch}}$), total FPGA adder delay scales as:

$$T_{\text{FPGA-adder}}(N) = t_{\text{route\_in}} + t_{\text{LUT}} + N \, t_{\text{carry}} + t_{\text{XOR}} + t_{\text{route\_out}}$$

At $N = 32$, boundary routing ($t_{\text{route\_in}} + t_{\text{route\_out}} \approx 2\,t_{\text{switch}} \approx 30\,t_{\text{carry}}$) plus 32 dedicated carry hops costs roughly $62\,t_{\text{carry}}$ plus LUT/XOR delay.
By contrast, a 3-level LUT4 carry-lookahead tree crosses roughly six intermediate switch-matrix hops plus entry/exit routing ($8\,t_{\text{switch}} \approx 120\,t_{\text{carry}}$), losing ~2× on FPGA silicon despite shorter theoretical gate depth.

Toggle `CIN[0]`, operand bits, and `Combinational (F0/F1)` vs. `Pipelined (Reg0/Reg1)` to trace how 4 adder bits map across `CLS0` and `CLS1` inside one Gowin CFU tile:

<FpgaCarryChainVisualizer />

**Takeaway**: Always infer native `+` on FPGA silicon so Yosys rides Gowin's 2-bit-per-CLS dedicated carry spine (~2× faster than LUT4 lookahead across switch matrices).

## 2. Unified 33-Bit Subtraction and Comparisons

Supporting `SUB`, unsigned `SLTU`, and signed `SLT` needs neither a separate subtractor nor separate magnitude comparators.
Extending one 32-bit adder by one control bit `is_sub` and one top carry-out wire handles all four operations on a single carry spine.

### Shared Adder and Subtractor Datapath

Because two's-complement negation obeys $-b \equiv \lnot b + 1 \pmod{2^{32}}$, toggling one bit `is_sub` inverts `b` (`b_eff = is_sub ? ~b : b`) and injects `is_sub` into Bit 0's carry-in.
In SystemVerilog, padding both operands with `1'b0` captures Bit 31's carry-out cleanly inside Bit 32 via `{carry_out, sum} = {1'b0, a} + {1'b0, b_eff} + {32'd0, is_sub}`.
When `is_sub = 0` (`ADD`), the spine evaluates `a + b`; when `is_sub = 1` (`SUB`, `SLT`, or `SLTU`), it evaluates `a + ~b + 1`.

Switch `is_sub` between `0` and `1` in the datapath diagram to see one control wire steer both the inversion multiplexer and Bit-0 carry-in together:

<AdderSubtractorMuxDiagram />

### Unsigned Comparison from Carry Out

Unsigned comparison `SLTU` returns `1` when unsigned `a < b` and `0` otherwise, extracted directly from Bit 32 as `lt_unsigned = ~carry_out`.
Substituting bitwise inversion $\lnot b = (2^{32} - 1) - b$ shows why the exact 33-bit sum splits cleanly at threshold $2^{32}$:

$$\Sigma_{33} = a + \lnot b + 1 = 2^{32} + (a - b)$$

Because $a - b \in [-(2^{32} - 1), +(2^{32} - 1)]$, $\Sigma_{33}$ spans $[1, 2^{33} - 1]$:
- **No Borrow ($a \ge b$)**: $a - b \ge 0$ forces $\Sigma_{33} \ge 2^{32}$, setting Bit 32 (`carry_out`) to `1` and `lt_unsigned = ~carry_out = 0`.
- **Borrow Required ($a < b$)**: $a - b < 0$ forces $\Sigma_{33} < 2^{32}$, leaving Bit 32 (`carry_out`) at `0` and `lt_unsigned = ~carry_out = 1`.

Testing `a = 0, b = 1` yields $\Sigma_{33} = 2^{32} - 1$ (`carry_out = 0`, `lt_unsigned = 1`), while equal operands `a = 5, b = 5` yield $\Sigma_{33} = 2^{32}$ (`carry_out = 1`, `lt_unsigned = 0`).

Switch across `0 vs 1 (Borrow)`, `5 vs 5 (Equal)`, and `12 vs 5 (No Borrow)` on the zoomed threshold band to watch Bit 32 cross $2^{32}$, or test full-scale endpoints:

<UnsignedBorrowThresholdDiagram />

### Signed Comparison and Overflow Correction

Signed comparison `SLT` sets `lt_signed = 1` when signed $a < b$, where reading wrapped difference sign `sum[31]` alone fails on signed overflow.
For example, $-2^{31} - 1$ (`0x8000_0000 - 1`) wraps to $+2^{31} - 1$ (`0x7FFF_FFFF`), flipping `sum[31]` to `0` and falsely claiming $-2^{31} \ge 1$.
Checking all four operand sign pairs defines the **signed overflow flag** $V$ marking when `sum[31]` disagrees with the true sign of $a - b$:

| `a[31]` (Sign of $a$) | `b[31]` (Sign of $b$) | True Range or Sign of $a - b$ | Can $a - b$ Overflow? | Overflow Condition $V$ |
| :---: | :---: | :--- | :---: | :--- |
| `0` ($a \ge 0$) | `0` ($b \ge 0$) | Fits in $[-(2^{31}-1), 2^{31}-1]$ | Never | `0` |
| `1` ($a < 0$) | `1` ($b < 0$) | Fits in $[-(2^{31}-1), 2^{31}-1]$ | Never | `0` |
| `0` ($a \ge 0$) | `1` ($b < 0$) | Strictly positive ($> 0$) | Yes, if wrapped `sum[31] == 1` | `1` when `sum[31] != a[31]` |
| `1` ($a < 0$) | `0` ($b \ge 0$) | Strictly negative ($< 0$) | Yes, if wrapped `sum[31] == 0` | `1` when `sum[31] != a[31]` |

XORing `sum[31]` with $V$ cancels that overflow flip across every 32-bit pair:

$$V = (a_{31} \oplus b_{31}) \land (\text{sum}_{31} \oplus a_{31}), \qquad \text{lt\_signed} = \text{sum}_{31} \oplus V$$

On `INT32_MIN - 1` (`a[31] = 1, b[31] = 0, sum[31] = 0`), $V = (1 \oplus 0) \land (0 \oplus 1) = 1$, restoring `lt_signed = 0 ^ 1 = 1`.

Select `0 vs INT32_MIN` in the comparator flag diagram to watch $V = 1$ cancel the wrapped sign bit on $0 - (-2^{31})$:

<AluComparatorDiagram />

Together, [`adder_subtractor`](../rtl/core/alu.sv#L67-L80) computes `sum`, `lt_signed`, and `lt_unsigned` in 14 lines of combinational SystemVerilog:

<!-- book-sync: adder_subtractor -->
<<< @/systems/brain/rtl/core/alu.sv#L67-L80

**Takeaway**: One 33-bit carry-chain adder/subtractor executes `ADD`, `SUB`, `SLTU` (`~carry_out`), and `SLT` (`sum[31] ^ V`) with only a few extra gates.

## 3. Mirror-Reversible Barrel Shifter and Complete ALU

Pairing a single-cycle logarithmic barrel shifter and bitwise logic bank with our 33-bit adder completes [`alu.sv`](../rtl/core/alu.sv).

### Shared Right-Shift Cascade with Bit Reversal

A 5-stage power-of-two barrel shifter (`shamt = b[4:0]` steering shifts of 1, 2, 4, 8, and 16 with shared `fill_bit = 1'b0` for `SRL` or `a[31]` for `SRA`) cuts switch count from 992 (flat 32-to-1 muxes) to $5 \times 32 = 160$ 2-to-1 multiplexers.
Duplicating a second 160-switch cascade for left shifts (`SLL`) would burn 320 multiplexers—roughly double the LUT4 budget.

Instead, [`alu.sv`](../rtl/core/alu.sv) exploits mirror symmetry: a left shift is a right shift seen in reverse.
On 8 bits, reversing `0000_0011` gives `1100_0000`, shifting right by 2 with zero fill gives `0011_0000`, and reversing back gives `0000_1100` (`0000_0011 << 2`).
Setting `is_left = 1` reverses input wires (`shift_in[i] = a[31 - i]`), runs the single right-shift cascade with `fill_bit = 1'b0`, and reverses stage `s4` back (`shift_out[i] = s4[31 - i]`).
Every surviving lane $i + k \le 31$ maps $i \mapsto (31 - i) - k \mapsto 31 - ((31 - i) - k) = i + k$, shrinking total switches from 320 down to 224 (160 shift switches plus 64 reversal switches) for just two extra multiplexer levels.
Constant-bound `for` loops inside `always_comb` unroll spatially into parallel wire multiplexers at synthesis time, and `{N{bit}}` replicates `fill_bit` across vacated lanes.

Trace the 8-lane `SLL` mode in the reversible shifter schematic to see outer bit-reversal crossovers wrap the `>>1`, `>>2`, and `>>4` stages:

<BarrelShifterVisualizer />

The [`barrel_shifter`](../rtl/core/alu.sv#L96-L115) block uses local parameter `XLEN = 32` to implement `SLL`, `SRL`, and `SRA` in 20 lines:

<!-- book-sync: barrel_shifter -->
<<< @/systems/brain/rtl/core/alu.sv#L96-L115

### Four-Bit Operation Encoding and Latch-Free Result Mux

[`alu.sv`](../rtl/core/alu.sv) exposes operands `a` and `b`, 4-bit selector `op`, 32-bit `result`, and a 1-bit `zero` flag:

<!-- book-sync: alu["module alu".."ALU module port list"] -->
<<< @/systems/brain/rtl/core/alu.sv#L30-L36

Packing `op[3:0] = {alt, funct3}` aligns the ALU selector directly with RISC-V instruction bits (`funct3` from `Bits 14..12`, plus `alt = insn[30]` on register `OP` and immediate shifts, forced to `0` on non-shift `OP-IMM`), minimizing upstream decode logic:

| 4-Bit `op` | Constant Name | Functional Block | Output Expression |
| :---: | :--- | :--- | :--- |
| `4'b0000` | `ALU_ADD` | 33-bit Adder | `a + b` |
| `4'b1000` | `ALU_SUB` | 33-bit Adder | `a + ~b + 1` |
| `4'b0001` | `ALU_SLL` | Barrel Shifter | `a << b[4:0]` |
| `4'b0010` | `ALU_SLT` | 33-bit Adder | `{31'd0, sum[31] ^ signed_overflow}` |
| `4'b0011` | `ALU_SLTU` | 33-bit Adder | `{31'd0, ~carry_out}` |
| `4'b0100` | `ALU_XOR` | Bitwise Bank | `a ^ b` |
| `4'b0101` | `ALU_SRL` | Barrel Shifter | `a >> b[4:0]` |
| `4'b1101` | `ALU_SRA` | Barrel Shifter | `$signed(a) >>> b[4:0]` |
| `4'b0110` | `ALU_OR` | Bitwise Bank | `a \| b` |
| `4'b0111` | `ALU_AND` | Bitwise Bank | `a & b` |
| Unused 6 codes | `default` | Result MUX | `32'd0` |

Continuous assignment `zero = (result == 32'd0)` builds a 32-input NOR reduction tree on `result`, allowing downstream branches to test equality without a separate comparator.

Step across operations and operand presets in the ALU datapath explorer to watch `op` steer internal flags and select the final output:

<AluDatapathExplorer />

Per [Appendix A](../reference/gw2a_fpga_platform.md#systemverilog-synthesis-contracts-for-gowin), pre-assigning `result = 32'd0` ahead of `case (op)` inside [`result_mux`](../rtl/core/alu.sv#L120-L135) prevents inferred latches across the six unused selector encodings:

<!-- book-sync: result_mux -->
<<< @/systems/brain/rtl/core/alu.sv#L120-L135

### Verilator Simulation and Oracle Lockstep

[`Makefile`](../tb/Makefile) compiles [`alu.sv`](../rtl/core/alu.sv) with Verilator (`-Wall`) into native C++ driven by Python coroutines in Cocotb.
After driving `op`, `a`, and `b` and advancing simulated time by 1 ns, [`test_alu.py`](../tb/test_alu.py) checks `result` and `zero` against Python math (`expected_alu`) and real [`Oracle.step()`](../sim/oracle.py#L761-L801) instruction execution via [`oracle_alu_eval`](../tb/test_alu.py#L130-L138):

<!-- book-sync: oracle_alu_eval -->
<<< @/systems/brain/tb/test_alu.py#L130-L138

Running `make -C systems/brain/tb MODULE=test_alu` exercises carry/overflow corners (`0xFFFF_FFFF + 1`, `INT32_MIN - 1`), all 81 `SLT`/`SLTU` boundary pairs, shift distances `0..31`, bitwise truth tables, and randomized `Oracle` lockstep vectors.
Yosys (`synth_gowin -top alu; check -assert`) catches structural netlist hazards (loops or undriven nets), while the `stat` primitive report alongside Verilator `-Wall` confirms zero latches and carry-chain inference on [`adder_subtractor`](../rtl/core/alu.sv#L67-L80).

**Takeaway**: Mirror bit reversal cuts barrel-shifter area from 320 to 224 switches, and `op = {alt, funct3}` lets one latch-free `alu.sv` match `Oracle` bit-for-bit.

## 4. Dual-Port Register File and LUT-RAM Synthesis

Implementing [Chapter 1](01_isa_and_binary_arithmetic.md#hardwired-zero-abi-roles-and-stationary-bitfields)'s 32 architectural registers (`x0`–`x31`, `x0` hardwired to `0`) requires two critical hardware choices: read-before-write isolation and reset-free LUT-RAM inference.

### Read-Before-Write Isolation and Hardwired Zero

RV32I instructions read up to two source registers (`rs1`, `rs2`)—such as R-type arithmetic, branches, and stores—and write up to one destination register (`rd`) in a single cycle.
[`regfile.sv`](../rtl/core/regfile.sv) therefore exposes two combinational read ports (`rdata1`, `rdata2`) alongside one clocked write port (`we`, `rd`, `wdata`).

Crucially, [`regfile.sv`](../rtl/core/regfile.sv) intentionally **omits combinational write-through forwarding** from `wdata` to `rdata1`/`rdata2`.
In a single-cycle `addi x1, x1, 1` datapath (`rdata1 -> ALU -> wdata`), forwarding `wdata` directly back to `rdata1` would close a combinational oscillation loop inside one clock period.
Keeping reads strictly **read-before-write** ensures the ALU always computes `x1_old + 1` while `always_ff @(posedge clk)` latches the new value at the rising edge.

Stage `addi x1, x1, 1` or a write targeting `x0` in the explorer, observe combinational reads before the edge, and click `Tick Rising Edge` to commit synchronous state:

<RegfileExplorer />

Inside module [`regfile`](../rtl/core/regfile.sv#L35-L63), `always_ff` guards writes with `we && (rd != REG_ZERO)` (`REG_ZERO = 5'd0`), while `always_comb` muxes `x0` reads to `32'd0` on both ports:

<!-- book-sync: REG_ZERO..regfile_read -->
<<< @/systems/brain/rtl/core/regfile.sv#L46-L61

### Omitting Bulk Reset to Target Duplicated LUT-RAM

[`regfile.sv`](../rtl/core/regfile.sv) omits a bulk hardware `rst_n` clear loop—matching RISC-V hardware initialized by startup code—for one concrete FPGA synthesis reason ([Appendix A](../reference/gw2a_fpga_platform.md#systemverilog-synthesis-contracts-for-gowin)).
Grouping four LUT4 configuration SRAM banks inside `CLS0`–`CLS1` forms a `16x4` simple dual-port (`1W1R`) `RAM16SDP4` cell with zero-cycle combinational reads and no global reset pin.
Adding an `if (!rst_n)` clear loop over all 32 entries forces Yosys to abandon `RAM16SDP4` and explode the register file into 1,024 discrete flip-flops plus massive LUT4 read multiplexers:

| Register Storage Implementation | Gowin FPGA Primitives Used | Read Timing | Bulk Reset Support | Tradeoff Summary |
| :--- | :--- | :--- | :--- | :--- |
| **Flip-Flop Array** (`always_ff` with `rst_n`) | Discrete 1-bit DFFs + wide LUT4 read muxes | Combinational (`0` cycles) | Instant hardware clear | High logic and routing area |
| **Distributed LUT-RAM** (no bulk reset) | Four LUT4s per `RAM16SDP4` (16×4 `1W1R`), duplicated for `2R` | Combinational (`0` cycles) | Firmware-initialized | Compact fabric area, zero read wait |
| **Block RAM** (hardened BSRAM tile) | Dedicated 6T SRAM blocks | Synchronous (`1` clock cycle) | Initialized or cleared via loop | Saves LUTs, breaks single-cycle reads |

Because each `RAM16SDP4` supplies one read port (`1W1R`), Yosys broadcasts the shared write port (`we && rd != 0`, `rd`, `wdata`) into **two duplicated read banks** (one for `rs1`, one for `rs2`).
Across 32 registers (two 16-entry depths) by eight 4-bit slices, `synth_gowin` maps both banks onto 32 `RAM16SDP4` primitives plus shallow 2-to-1 depth selectors (`MUX2_LUT5` / LUT muxes), reserving synchronous 1-cycle BSRAM tiles for Boot ROM and 64 KB on-chip memory.

Switch between `Duplicated 2R1W LUT-RAM (regfile.sv)` and `Single-Port 1RW BSRAM` and select `rs1`/`rs2` indices to contrast shared-write `RAM16SDP4` bank duplication against a single-port 6T BSRAM bank:

<MemoryArrayDiagram />

**Takeaway**: Omitting write-through forwarding breaks single-cycle combinational loops, and omitting bulk `rst_n` lets Yosys map `regfile.sv` onto 32 duplicated `RAM16SDP4` LUT-RAM primitives with zero read latency.

## 5. Immediate Bit-Slice Wiring and Sequential Verification

Immediate offsets in ALU, load/store, branch, and jump instructions require zero arithmetic gates—only parallel bit-slice wiring into one opcode multiplexer.

### Zero-Gate Bit-Slice Wiring Across Five Formats

Because [Chapter 1](01_isa_and_binary_arithmetic.md#hardwired-zero-abi-roles-and-stationary-bitfields) pinned the immediate sign bit uniformly at `insn[31]` across all five immediate formats, [`imm_gen.sv`](../rtl/core/imm_gen.sv) fans out `insn[31]` using `{N{insn[31]}}` replication and routes each format's payload bits straight into one shallow mux:

| Format | Opcodes (`Bits 6..0`) | Sign Fan-Out (`Bit 31`) | Payload Wire Mapping (`insn -> imm`) | Low-Bit Rule |
| :---: | :--- | :--- | :--- | :--- |
| **I-Type** | `LOAD` (`0x03`), `OP-IMM` (`0x13`), `JALR` (`0x67`) | `Bits 31..12` (20 copies) | `Bits 31..20 -> Bits 11..0` | Direct bit 0 |
| **S-Type** | `STORE` (`0x23`) | `Bits 31..12` (20 copies) | `Bits 31..25 -> Bits 11..5`, `Bits 11..7 -> Bits 4..0` | Direct bit 0 |
| **B-Type** | `BRANCH` (`0x63`) | `Bits 31..12` (20 copies) | `Bit 7 -> Bit 11`, `Bits 30..25 -> Bits 10..5`, `Bits 11..8 -> Bits 4..1` | `Bit 0 = 1'b0` |
| **U-Type** | `LUI` (`0x37`), `AUIPC` (`0x17`) | Already at top bit | `Bits 31..12 -> Bits 31..12` | `Bits 11..0 = 12'd0` |
| **J-Type** | `JAL` (`0x6F`) | `Bits 31..20` (12 copies) | `Bits 19..12 -> Bits 19..12`, `Bit 20 -> Bit 11`, `Bits 30..21 -> Bits 10..1` | `Bit 0 = 1'b0` |
| **Other** | `OP`, `SYSTEM`, reserved | `—` | `default -> 32'd0` | Zeroed safely |

Decoding `opcode = insn[6:0]` directly inside [`imm_gen.sv`](../rtl/core/imm_gen.sv) runs in parallel with the upcoming main control decoder instead of waiting serially behind it.

Switch between I, S, B, U, and J formats and toggle sign `Bit 31` in the wire router to trace every bit slice into the 32-bit `imm` output:

<ImmediateWireRouter />

Pre-assigning `imm = 32'd0;` ahead of `case (opcode)` inside [`imm_decode`](../rtl/core/imm_gen.sv#L52-L74) guarantees purely combinational synthesis across non-immediate and reserved opcodes:

<!-- book-sync: imm_decode -->
<<< @/systems/brain/rtl/core/imm_gen.sv#L52-L74

### Clocked Testbench and Oracle Lockstep Verification

[`regfile_imm_top.sv`](../tb/regfile_imm_top.sv) wraps [`regfile.sv`](../rtl/core/regfile.sv) and [`imm_gen.sv`](../rtl/core/imm_gen.sv) under Verilator (`-Wall`) for [`test_regfile_imm.py`](../tb/test_regfile_imm.py).
Launching a 20 ns (50 MHz) Cocotb `Clock` (`CLK_PERIOD_NS = 20`), the testbench verifies both **pre-edge** stability and **post-edge** capture across every write:

<!-- book-sync: test_regfile_write_enable_and_edge_timing['dut.rf_rs1.value = WRITE_TEST_REG'..'assert post_edge == PAT_X5_NEW'] -->
<<< @/systems/brain/tb/test_regfile_imm.py#L286-L299

Running `make -C systems/brain/tb MODULE=test_regfile_imm` covers three verification groups:
1. **Hardwired Zero and Register Isolation**: Confirms `x0` drops `we = 1` writes, `x1`–`x31` hold distinct patterns without aliasing, and dual read ports handle matching or distinct indices.
2. **Pre-Edge Isolation and Shadow Lockstep**: Verifies `we = 0` holds state, staged `wdata` stays hidden before `posedge rf_clk`, and 500 random cycles match Python before and after each clock edge.
3. **Immediate Boundaries and Oracle Equivalence**: Checks extremes across all five formats, confirms zero latch retention on reserved opcodes after driving an all-ones immediate (`imm = -1`), and checks 500 random instructions against `isa.decode_imm` plus [`Oracle`](../sim/oracle.py#L373-L819) on the trap-free observable subset.

During `Oracle` lockstep, byte loads/stores (`LB`, `SB`) test unaligned 12-bit offsets without word-alignment traps, while `JALR`, `BRANCH`, and `JAL` test 4-byte-aligned targets on `Oracle.step()` because [`Oracle._jump_to`](../sim/oracle.py#L609-L617) traps 2-byte offsets.
Meanwhile, `isa.decode_imm` separately verifies all sub-word offset bits (`Bit 0` on `JALR` and `Bit 1` on `JALR`/`BRANCH`/`JAL`).
Finally, Yosys (`synth_gowin` with `check -assert`) guards structural netlist integrity while `stat` plus Verilator `-Wall` confirm zero latches on both modules and `RAM16SDP4` inference on `regfile.sv`.

**Takeaway**: Parallel opcode decoding and `insn[31]` sign fan-out extract all five immediates with zero arithmetic gates, while pre/post-edge Cocotb tests, `Oracle` lockstep, and Yosys synthesis verify both timing and FPGA mapping.

## Key Ideas

Core Gowin FPGA tradeoffs and hardware invariants across the ALU, register file, and immediate generator:

- **Hardwired carry spines beat LUT4 lookahead**: On the GW2A, 0.3–0.6 ns switch-matrix hops make a 3-level LUT4 carry-lookahead tree ~2× slower than Yosys's native 2-bit-per-CLS CFU carry chain.
- **One 33-bit adder/subtractor**: Toggling `is_sub` reuses one carry spine for `ADD`, `SUB`, `SLTU` (`~carry_out`), and `SLT` (`sum[31] ^ V`).
- **Mirror-reversible barrel shifter**: Outer bit-reversal crossovers reuse one 5-stage right-shift cascade for `SLL`, cutting shift switches from 320 down to 224.
- **Instruction-aligned ALU selector**: Encoding `op = {alt, funct3}` feeds one default-zero latch-free `case` mux while `zero = (result == 32'd0)` serves downstream branch checks.
- **Read-before-write `RAM16SDP4` register file**: Omitting combinational write-through prevents same-cycle feedback loops, and omitting bulk `rst_n` maps `x1`–`x31` onto 32 duplicated `RAM16SDP4` LUT-RAM primitives.
- **Zero-gate parallel immediate wiring**: Decoding `insn[6:0]` locally and replicating `insn[31]` extracts all five signed immediate formats in parallel with main instruction decode.
