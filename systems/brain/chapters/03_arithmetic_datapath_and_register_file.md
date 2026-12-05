# Chapter 3 Arithmetic Datapath and Register File
<!-- chapter-template: v1 -->

Every millisecond, the quadruped's `brain` processor executes thousands of instructions to sample joint sensors, clamp actuator commands, and stabilize balance inside a 20 ns (50 MHz) clock cycle.
In [Chapter 1](01_digital_silicon_and_fpga_architecture.md), we built CMOS gates, flip-flops, 6T SRAM arrays, and Gowin FPGA logic tiles; in [Chapter 2](02_isa_and_binary_arithmetic.md), we pinned down RISC-V binary arithmetic, instruction formats, and the `Oracle` contract.
Now we implement and verify the core hardware blocks of the processor datapath: the 32-bit **Arithmetic Logic Unit** (**ALU**), the dual-port register file, and the immediate bit-slice decoder.

After completing this chapter, you will be able to:
- Compare ripple-carry, hierarchical carry-lookahead, and Gowin CFU/CLS carry-chain adders quantitatively.
- Unify subtraction, unsigned (`SLTU`) and signed (`SLT`) comparisons, and reversible logarithmic bit shifts inside [`alu.sv`](../rtl/core/alu.sv).
- Verify combinational and clocked RTL against `Oracle` via Verilator and Cocotb lockstep testbenches (`test_alu`, `test_regfile_imm`).
- Synthesize a 32×32 dual-port register file onto duplicated `RAM16SDP4` distributed LUT-RAM without combinational read-write loops.
- Extract all five signed RISC-V immediate formats in parallel using pure bit-slice wiring inside [`imm_gen.sv`](../rtl/core/imm_gen.sv).

The first three sections assemble and verify the stateless 32-bit ALU, progressing from single-bit adders and FPGA carry spines to unified comparisons and the barrel shifter.
The final two sections connect [Chapter 1](01_digital_silicon_and_fpga_architecture.md)'s clocked flip-flops and duplicated `2R1W` LUT-RAM banks to [`regfile.sv`](../rtl/core/regfile.sv) and [`imm_gen.sv`](../rtl/core/imm_gen.sv).

The diagram below previews the three parallel datapath units and output multiplexer inside [`alu.sv`](../rtl/core/alu.sv):

```mermaid
flowchart TD
    IN["a (32b), b (32b)<br/>op (4b)"] --> ADD["33b Adder<br/>ADD, SUB<br/>SLT, SLTU"]
    IN --> SHF["Barrel Shifter<br/>SLL, SRL<br/>SRA"]
    IN --> LOG["Bitwise Bank<br/>XOR, OR<br/>AND"]
    ADD --> MUX["Result MUX<br/>case (op)"]
    SHF --> MUX
    LOG --> MUX
    MUX --> OUT["result (32b)<br/>zero (1b)"]
```

## 1. Binary Adders and FPGA Carry-Chain Mapping

Addition drives address offsets, loop increments, subtraction, and ordered comparisons inside every instruction.
Tracing addition from single-bit gates to custom carry trees and Gowin FPGA tiles reveals why FPGAs pack hardwired carry spines inside every logic tile.

### Half Adders and Full Adders

Adding two single bits $a_0$ and $b_0$ produces a 2-bit sum in $\{0, 1, 2\}$, which a **half adder** computes via sum $s_0 = a_0 \oplus b_0$ and outgoing carry $c_1 = a_0 \land b_0$.
[Chapter 2](02_isa_and_binary_arithmetic.md#binary-addition-and-carry-propagation) established that every higher column $i$ adds three bits obeying $a_i + b_i + c_i = s_i + 2c_{i+1} \in \{0, 1, 2, 3\}$.
A 3-input **full adder** implements that single-column identity:

| $a_i$ | $b_i$ | $c_i$ | Exact Sum | Kept Bit $s_i$ | Carry Out $c_{i+1}$ |
| :---: | :---: | :---: | :---: | :---: | :---: |
| `0` | `0` | `0` | $0$ | `0` | `0` |
| `0` | `0` | `1` | $1$ | `1` | `0` |
| `0` | `1` | `0` | $1$ | `1` | `0` |
| `0` | `1` | `1` | $2$ | `0` | `1` |
| `1` | `0` | `0` | $1$ | `1` | `0` |
| `1` | `0` | `1` | $2$ | `0` | `1` |
| `1` | `1` | `0` | $2$ | `0` | `1` |
| `1` | `1` | `1` | $3$ | `1` | `1` |

Sum bit $s_i$ computes the 3-input odd-parity XOR, while $c_{i+1}$ asserts when both $a_i$ and $b_i$ equal `1` or when one equals `1` alongside incoming $c_i = 1$:

$$s_i = a_i \oplus b_i \oplus c_i, \qquad c_{i+1} = (a_i \land b_i) \lor (c_i \land (a_i \oplus b_i))$$

Setting $a_i = b_i = c_i = 1$ yields $s_i = 1 \oplus 1 \oplus 1 = 1$ and $c_{i+1} = (1 \land 1) \lor (1 \land 0) = 1$, matching $1 + 1 + 1 = 3$.
In SystemVerilog, a single-bit full adder maps directly from those two boolean expressions onto combinational wires:

```systemverilog
logic a_i, b_i, c_i, p_i, s_i, c_next;

assign p_i    = a_i ^ b_i;                      // Propagate term shared by sum and carry
assign s_i    = p_i ^ c_i;                      // Odd-parity sum bit
assign c_next = (a_i & b_i) | (p_i & c_i);      // Carry out when both 1 or one 1 + carry in
```

Toggle $a_i$, $b_i$, and $c_i$ in the schematic to watch two half adders and one OR gate build a full adder:

<HalfFullAdderDiagram />

### Ripple-Carry and Hierarchical Lookahead Adders

Wiring outgoing carry $c_{i+1}$ of Bit $i$ into Bit $i+1$ builds an $N$-bit **ripple-carry adder**.
That chain minimizes gate count, yet every upper column must wait for its right-hand carry wire to settle.
Testing `0xFFFF_FFFF + 1` exposes the worst-case critical path across 32 bits: Column 0 emits $c_1 = 1$, and columns 1 through 31 each hold $a_i = 1, b_i = 0$, forcing one carry through every column.
With one full adder taking propagation delay $t_{\text{FA}}$, worst-case delay scales linearly as $t_{\text{ripple}} \approx N \, t_{\text{FA}}$ ($O(N)$), so an illustrative $t_{\text{FA}} = 0.3\text{ ns}$ puts 32-bit ripple near $9.6\text{ ns}$.

Switch between `Worst-Case Ripple (15 + 1)` and `Equal-Bit Halt (12 + 12)` to contrast a full 4-stage carry chain against columns that never forward carries:

<RippleCarryVisualizer />

Eliminating that serial wait asks what Bit $i$ can predict from $a_i$ and $b_i$ alone before $c_i$ arrives, splitting the column outcome into three roles:
- **Carry Generate ($G_i = a_i \land b_i$)**: Both inputs equal `1`, so column $i$ originates $c_{i+1} = 1$ regardless of $c_i$.
- **Carry Propagate ($P_i = a_i \oplus b_i$)**: Exactly one input equals `1`, so column $i$ forwards $c_i$ unchanged to $c_{i+1}$.
- **Carry Kill ($G_i = P_i = 0$)**: Both inputs equal `0`, so column $i$ forces $c_{i+1} = 0$.

Those flags turn column carry-out into $c_{i+1} = G_i \lor (P_i \land c_i)$.
Unrolling from $c_0$ across four bits computes all four carries in two gate levels:

$$
\begin{aligned}
c_1 &= G_0 \lor (P_0 \land c_0) \\
c_2 &= G_1 \lor (P_1 \land G_0) \lor (P_1 \land P_0 \land c_0) \\
c_3 &= G_2 \lor (P_2 \land G_1) \lor (P_2 \land P_1 \land G_0) \lor (P_2 \land P_1 \land P_0 \land c_0) \\
c_4 &= G_3 \lor (P_3 \land G_2) \lor (P_3 \land P_2 \land G_1) \lor (P_3 \land P_2 \land P_1 \land G_0) \lor (P_3 \land P_2 \land P_1 \land P_0 \land c_0)
\end{aligned}
$$

Adding 4-bit `1011` (`11`) and `0101` (`5`) with $c_0 = 0$ sets $G_0 = 1$ and $P_1 = P_2 = P_3 = 1$, resolving $c_1 = c_2 = c_3 = c_4 = 1$ simultaneously so $s_i = P_i \oplus c_i$ gives `0000` with carry-out `1` ($11 + 5 = 16$).

Flat unrolling to 32 bits requires a 33-input gate whose [Chapter 1](01_digital_silicon_and_fpga_architecture.md#fan-in-scaling-and-critical-paths) lumped $RC$ delay scales as $33 \times 34 R C_d = 1122 R C_d$ ($187\times$ a 2-input gate), wiping out any gain.
Instead, a **hierarchical carry-lookahead adder** (**CLA**) caps gate fan-in at five inputs across powers of 4.
Each 4-bit block summarizes its group behavior using two block flags:

$$P^*_k = P_{4k+3} \land P_{4k+2} \land P_{4k+1} \land P_{4k}$$

$$G^*_k = G_{4k+3} \lor (P_{4k+3} \land G_{4k+2}) \lor (P_{4k+3} \land P_{4k+2} \land G_{4k+1}) \lor (P_{4k+3} \land P_{4k+2} \land P_{4k+1} \land G_{4k})$$

Because $(G^*_k, P^*_k)$ obey the exact same recurrence as single bits, a 4-way CLA tree of depth $L = \lceil \log_4 N \rceil$ solves any width (such as 16 bits at $L = 2$) in three phases:
1. **Phase 1 (Leaf Flags and Group Summaries)**: Every column computes $(G_i, P_i)$ in parallel, and each 4-bit block exports $(G^*_k, P^*_k)$ upward.
2. **Phase 2 (Root and Intra-Block Carries)**: The root resolves block carries $c_4, c_8, c_{12}, c_{16}$ from $c_0$, then each block resolves its internal carries in parallel.
3. **Phase 3 (Parallel Sum Ladder)**: All 16 columns compute $s_i = P_i \oplus c_i$ together in one final XOR gate stage.

Counting bounded-fan-in gate levels—1 leaf level, $N - 1$ two-level ripple hops vs. $2L - 1$ two-level tree passes, and 1 final XOR—gives gate depths $D_{\text{ripple}}(N) = 2N$ versus $D_{\text{CLA}}(N) = 4\lceil \log_4 N \rceil$:

| Word Width $N$ | Ripple Depth $D_{\text{ripple}}(N)$ | 4-Way CLA Depth $D_{\text{CLA}}(N)$ | Speedup |
| :---: | :---: | :---: | :---: |
| 4 bits | 8 stages | 4 stages | $2.0\times$ |
| 16 bits | 32 stages | 8 stages | $4.0\times$ |
| 32 bits | 64 stages | 12 stages | $5.3\times$ |

Run `Full Tree Carry (0xFFFF + 1)` to trace Phase 1 group generation, Phase 2 carry fan-down, and Phase 3 parallel sum output:

<CarryLookaheadTreeVisualizer />

### Mapping Adders onto Gowin FPGA Logic Tiles

Custom silicon routes logarithmic lookahead trees over dedicated metal, whereas [Chapter 1](01_digital_silicon_and_fpga_architecture.md#programmable-interconnect-and-switch-matrices) showed that an FPGA's switch matrix penalizes every inter-tile hop by $0.3\text{–}0.6\text{ ns}$.
In SystemVerilog, writing a concatenated 33-bit addition maps directly onto the paired 2-bit ALU chains inside our GW2A CFU tiles:

```systemverilog
assign {cout, sum} = {1'b0, a} + {1'b0, b} + {32'd0, cin};  // Yosys maps onto CFU carry spine
```

Recall from [Chapter 1](01_digital_silicon_and_fpga_architecture.md#complete-configurable-logic-tile-anatomy) that each CFU packs three ALU-capable sections (`CLS0`–`CLS2`) carrying two LUT4s, two flip-flops (`Reg0`/`Reg1`), and a 2-bit carry/XOR spine—computing **2 bits per CLS** (6 bits per CFU) with zero switch-matrix hops between adjacent bits:
- **Switch-Matrix Operand Delivery**: General routing delivers `a` and `b` into all $N$ LUT4 inputs simultaneously ($t_{\text{route\_in}}$), while a dedicated entry slice initializes `CIN[0]`.
- **Per-Bit LUT4 (`P_i` and `G_i`)**: Within each CLS, `LUT4_0` and `LUT4_1` compute local $P_i = a_i \oplus b_i$ and $G_i = a_i \land b_i$ in parallel ($t_{\text{LUT}}$).
- **Hardwired Horizontal Carry Spine**: Each CLS pairs two carry multiplexers (`COUT = P_i ? CIN : G_i`) wired along dedicated intra-CFU and neighbor metal ($t_{\text{carry}}$ per bit).
- **Sum XOR, Optional Registers, and Exit Slice**: Dedicated Sum XOR gates evaluate `sum[i] = P_i ^ CIN` ($t_{\text{XOR}}$) feeding either bypass `F0/F1` or `Reg0/Reg1`, while a zero-input top exit slice (`a=0, b=0`) exports `COUT[N-1]` ($t_{\text{route\_out}}$).

With each hardwired carry hop $t_{\text{carry}}$ roughly 15 times faster than one switch-matrix hop ($t_{\text{switch}}$), total FPGA adder delay becomes:

$$T_{\text{FPGA-adder}}(N) = t_{\text{route\_in}} + t_{\text{LUT}} + N \, t_{\text{carry}} + t_{\text{XOR}} + t_{\text{route\_out}}$$

Counting both boundary routes ($t_{\text{route\_in}} + t_{\text{route\_out}} \approx 2\,t_{\text{switch}} \approx 30\,t_{\text{carry}}$) alongside 32 carry hops costs about $62\,t_{\text{carry}}$ plus LUT/XOR delay.
By contrast, a 3-level LUT4 lookahead tree traverses roughly six intermediate switch-matrix hops plus entry and exit routing ($8\,t_{\text{switch}} \approx 120\,t_{\text{carry}}$), making the dedicated carry spine roughly twice as fast on FPGA silicon.

Toggle `CIN[0]`, operand bits, and `Combinational (F0/F1)` vs. `Pipelined (Reg0/Reg1)` to trace how 4 adder bits map across `CLS0` and `CLS1` inside one Gowin CFU tile:

<FpgaCarryChainVisualizer />

**Takeaway**: Hierarchical lookahead cuts carry delay from $O(N)$ to $O(\log N)$ on custom silicon, while mapping two bits per CLS onto Gowin's dedicated CFU carry spine avoids inter-tile switch-matrix penalties.

## 2. Unified Subtraction and Comparisons

Supporting `SUB`, signed `SLT`, and unsigned `SLTU` needs neither a separate subtractor nor separate magnitude comparators.
Extending one 32-bit adder by one carry-in bit and one extra top output bit performs addition, subtraction, and both RISC-V comparisons on a single datapath.

### Shared Adder and Subtractor Datapath

[Chapter 2](02_isa_and_binary_arithmetic.md#unified-addition-negation-and-subtraction) showed that two's-complement negation inverts every bit and adds one: $-b \equiv \lnot b + 1 \pmod{2^{32}}$.
Hardware therefore toggles one control bit `is_sub` to invert `b` (`b_eff = is_sub ? ~b : b`) and injects `is_sub` into Bit 0's carry-in.
In SystemVerilog, braces `{hi, lo}` concatenate wires end to end, so padding both operands with `1'b0` captures Bit 31's carry-out inside Bit 32.
Evaluating `{carry_out, sum} = {1'b0, a} + {1'b0, b_eff} + {32'd0, is_sub}` computes both outputs in one addition.
When `is_sub = 0` (`ADD`), the spine evaluates `a + b`; when `is_sub = 1` (`SUB`, `SLT`, or `SLTU`), it evaluates `a + ~b + 1`.

Switch `is_sub` between `0` and `1` in the datapath diagram to see one wire steer both the inversion multiplexer and Bit-0 carry-in together:

<AdderSubtractorMuxDiagram />

### Unsigned Comparison from Carry Out

Unsigned comparison `SLTU` returns `1` when unsigned `a < b` and `0` otherwise, which our 33-bit subtractor extracts directly as `lt_unsigned = ~carry_out`.
Because bitwise inversion obeys $\lnot b = (2^{32} - 1) - b$ ([Chapter 2](02_isa_and_binary_arithmetic.md#unified-addition-negation-and-subtraction)), the exact 33-bit sum before truncation equals:

$$\Sigma_{33} = a + \lnot b + 1 = 2^{32} + (a - b)$$

Because $a - b \in [-(2^{32} - 1), +(2^{32} - 1)]$, $\Sigma_{33}$ spans $[1, 2^{33} - 1]$ and splits at threshold $2^{32}$:
- **No Borrow ($a \ge b$)**: $a - b \ge 0$ gives $\Sigma_{33} \ge 2^{32}$, forcing Bit 32 (`carry_out`) to `1` and `lt_unsigned = ~carry_out = 0`.
- **Borrow Required ($a < b$)**: $a - b < 0$ gives $\Sigma_{33} < 2^{32}$, leaving Bit 32 (`carry_out`) at `0` and `lt_unsigned = ~carry_out = 1`.

Testing `a = 0, b = 1` gives $\Sigma_{33} = 2^{32} - 1$ (`carry_out = 0`, `lt_unsigned = 1`), whereas equal operands `a = 5, b = 5` give $\Sigma_{33} = 2^{32}$ (`carry_out = 1`, `lt_unsigned = 0`).

Switch across `0 vs 1 (Borrow)`, `5 vs 5 (Equal)`, and `12 vs 5 (No Borrow)` on the zoomed threshold band to watch Bit 32 cross $2^{32}$, or test full-scale endpoints:

<UnsignedBorrowThresholdDiagram />

### Signed Comparison and Overflow Correction

Moving from unsigned to signed comparison (`SLT`) sets `lt_signed = 1` when signed $a < b$ and `0` otherwise.
Reading wrapped difference sign `sum[31]` alone fails when $a - b$ crosses $[-2^{31}, 2^{31} - 1]$.
For example, $-2^{31} - 1$ (`0x8000_0000 - 1`) wraps to $+2^{31} - 1$ (`0x7FFF_FFFF`), leaving `sum[31] = 0` and falsely claiming $-2^{31} \ge 1$.
Checking all four operand sign combinations determines the **signed overflow flag** $V$ marking when `sum[31]` flips opposite to the true sign of $a - b$:

| `a[31]` (Sign of $a$) | `b[31]` (Sign of $b$) | True Range or Sign of $a - b$ | Can $a - b$ Overflow? | Overflow Condition $V$ |
| :---: | :---: | :--- | :---: | :--- |
| `0` ($a \ge 0$) | `0` ($b \ge 0$) | Fits in $[-(2^{31}-1), 2^{31}-1]$ | Never | `0` |
| `1` ($a < 0$) | `1` ($b < 0$) | Fits in $[-(2^{31}-1), 2^{31}-1]$ | Never | `0` |
| `0` ($a \ge 0$) | `1` ($b < 0$) | Strictly positive ($> 0$) | Yes, if wrapped `sum[31] == 1` | `1` when `sum[31] != a[31]` |
| `1` ($a < 0$) | `0` ($b \ge 0$) | Strictly negative ($< 0$) | Yes, if wrapped `sum[31] == 0` | `1` when `sum[31] != a[31]` |

XORing `sum[31]` with $V$ cancels that overflow flip on every input:

$$V = (a_{31} \oplus b_{31}) \land (\text{sum}_{31} \oplus a_{31}), \qquad \text{lt\_signed} = \text{sum}_{31} \oplus V$$

On our `INT32_MIN - 1` test (`a[31] = 1, b[31] = 0, sum[31] = 0`), $V = (1 \oplus 0) \land (0 \oplus 1) = 1$, restoring `lt_signed = 0 ^ 1 = 1`.
That algebraic identity matches [Chapter 2](02_isa_and_binary_arithmetic.md#equality-and-ordered-comparisons)'s sign-bit comparison theorem across all possible signed inputs.

Select `0 vs INT32_MIN` in the comparator flag diagram to watch $V = 1$ cancel the wrapped sign bit on $0 - (-2^{31})$:

<AluComparatorDiagram />

Together, [`adder_subtractor`](../rtl/core/alu.sv#L67-L80) produces `sum`, `lt_signed`, and `lt_unsigned` in 14 lines of combinational SystemVerilog:

<!-- book-sync: adder_subtractor -->
<<< @/systems/brain/rtl/core/alu.sv#L67-L80

**Takeaway**: One 33-bit adder/subtractor spine handles `ADD`, `SUB`, unsigned `SLTU` (via inverted carry-out), and signed `SLT` (via overflow-corrected sign bit) with only a few extra gates.

## 3. Logarithmic Barrel Shifter and Complete ALU

Combining a logarithmic shifter and a bitwise gate bank with our 33-bit adder completes [`alu.sv`](../rtl/core/alu.sv).
Aligning its operation selector directly with RISC-V instruction bits keeps downstream decoding minimal while simulation checks lockstep equivalence against [Chapter 2](02_isa_and_binary_arithmetic.md)'s Python oracle.

### Five-Stage Binary Multiplexer Cascade

RV32I executes three variable-distance bit shifts: logical left (`SLL`), logical right (`SRL`), and arithmetic right (`SRA`), across shift distances `0..31`.
Stepping one bit per cycle wastes up to 31 clock ticks, whereas wiring direct 32-to-1 multiplexers per output bit costs $32 \times 31 = 992$ 2-to-1 switches per direction.
Instead, writing shift count `shamt = b[4:0]` in binary splits any shift $k \in [0, 31]$ into five power-of-two moves:

$$k = 16 \cdot \text{shamt}_4 + 8 \cdot \text{shamt}_3 + 4 \cdot \text{shamt}_2 + 2 \cdot \text{shamt}_1 + 1 \cdot \text{shamt}_0$$

Chaining five stages of 32 parallel 2-to-1 multiplexers covers all 32 distances in $5 = \log_2 32$ stages.
Stage $i$ shifts right by 1, 2, 4, 8, or 16 when its `shamt` bit is `1` and passes wires unchanged when `0`.
Active right-shift stages inject a shared `fill_bit` into vacated upper lanes (`1'b0` for `SRL`, or `a[31]` for `SRA`).
Total switches drop from 992 down to $5 \times 32 = 160$ multiplexers, while reading `b[4:0]` enforces modulo-32 masking with zero extra logic.

Toggle `shamt` bits in the five-stage cascade to highlight active power-of-two stages while inactive stages pass wires untouched:

<BarrelShifterCascadeDiagram />

### Shared Shifter with Bit Reversal

A left shift is a right shift seen in a mirror.
On 8 bits, reversing `0000_0011` gives `1100_0000`, shifting right by 2 with zero fill gives `0011_0000`, and reversing back gives `0000_1100`, matching `0000_0011 << 2`.
Rather than duplicating a second 160-multiplexer cascade for left shifts, [`alu.sv`](../rtl/core/alu.sv) adds one control bit `is_left` (`1` for `SLL`, `0` otherwise).
That signal reverses input wires (`shift_in[i] = a[31-i]`), runs the right-shift cascade with `fill_bit = 1'b0`, and reverses stage `s4` back (`shift_out[i] = s4[31-i]`).

For every lane satisfying $i + k \le 31$, that round-trip sends source bit $i$ to $(31 - i) - k$ and back to $31 - ((31 - i) - k) = i + k$.
Upper bits with $i + k \ge 32$ fall past index 31 while `fill_bit = 0` fills vacated low `Bits k-1..0`.
In SystemVerilog, `{N{bit}}` replicates one bit across `N` wires, and a constant-bound `for` loop inside `always_comb` instantiates parallel wire multiplexers spatially at synthesis time.
Reusing one right-shift cascade cuts total switches from 320 down to 224 (160 shift switches plus 64 reversal switches) at a cost of two extra multiplexer levels on the shifter critical path.

Trace the 8-lane `SLL` mode in the reversible shifter schematic to see outer bit-reversal crossovers wrap the `>>1`, `>>2`, and `>>4` stages:

<BarrelShifterVisualizer />

The [`barrel_shifter`](../rtl/core/alu.sv#L96-L115) block in [`alu.sv`](../rtl/core/alu.sv) uses local parameter `XLEN = 32` to implement all three shift instructions in 20 lines:

<!-- book-sync: barrel_shifter -->
<<< @/systems/brain/rtl/core/alu.sv#L96-L115

### Four-Bit Operation Encoding and Multiplexer

[`alu.sv`](../rtl/core/alu.sv) declares five ports matching our 32-bit RV32I datapath: operands `a` and `b`, 4-bit selector `op`, `result`, and a 1-bit `zero` flag.

<!-- book-sync: alu["module alu".."ALU module port list"] -->
<<< @/systems/brain/rtl/core/alu.sv#L30-L36

Our selector packs two instruction fields into four bits as `op[3:0] = {alt, funct3}`, pairing 3-bit `funct3` (`Bits 14..12`) with modifier bit `alt`.
On register-register `OP` instructions and immediate shifts (`SLLI`, `SRLI`, `SRAI`), `alt` comes from instruction Bit 30 (`funct7[5]`).
On the six non-shift immediate operations (`ADDI`, `SLTI`, `SLTIU`, `XORI`, `ORI`, `ANDI`), the upstream decoder forces `alt = 0`.
In SystemVerilog, `$signed(a) >>> b[4:0]` denotes a sign-preserving arithmetic right shift, matching our `fill_bit = a[31]` barrel shifter.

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

Continuous assignment `zero = (result == 32'd0)` builds a 32-input OR-then-invert (`NOR`) reduction tree on `result`, allowing downstream branch logic to test equality without a separate comparator.

Step across operations and operand presets in the ALU datapath explorer to watch `op` steer internal flags and feed the output multiplexer:

<AluDatapathExplorer />

Pre-assigning `result = 32'd0` ahead of `case (op)` inside [`result_mux`](../rtl/core/alu.sv#L120-L135) guarantees zero inferred latches across all 16 encodings, including the six unused selector values:

<!-- book-sync: result_mux -->
<<< @/systems/brain/rtl/core/alu.sv#L120-L135

### Verilator Simulation and Oracle Lockstep

To verify [`alu.sv`](../rtl/core/alu.sv) rigorously, [`Makefile`](../tb/Makefile) compiles the SystemVerilog via Verilator (`-Wall`) into native C++ driven by Python coroutines under **Cocotb**.
Each test drives `op`, `a`, and `b`, then advances simulated time by 1 ns so Verilator evaluates all combinational wires.
It checks `result` and `zero` against pure Python math (`expected_alu`), and cross-checks `result` against real instruction execution using [`oracle_alu_eval`](../tb/test_alu.py#L130-L138):

<!-- book-sync: oracle_alu_eval -->
<<< @/systems/brain/tb/test_alu.py#L130-L138

Inside [`oracle_alu_eval`](../tb/test_alu.py#L130-L138), each check packs an authentic `OP` instruction word via `OP_TO_RV32I` and steps [`Oracle.step()`](../sim/oracle.py#L761-L801) to confirm bit-exact wire equality.
Running `make -C systems/brain/tb MODULE=test_alu` tests carry/overflow corners (`0xFFFF_FFFF + 1`, `INT32_MIN - 1`), all 81 `SLT`/`SLTU` boundary pairs, shift distances `0..31`, bitwise truth tables, and randomized `Oracle` lockstep vectors.
Synthesis with Yosys (`synth_gowin -top alu`) maps [`adder_subtractor`](../rtl/core/alu.sv#L67-L80) onto the FPGA's dedicated carry-slice chain and compiles [`barrel_shifter`](../rtl/core/alu.sv#L96-L115) plus [`result_mux`](../rtl/core/alu.sv#L120-L135) onto LUT4 and local MUX tiles with zero inferred latches.

**Takeaway**: Five power-of-two stages plus mirror bit-reversal shrink variable shifts to 224 switches, and encoding `op = {alt, funct3}` lets one latch-free SystemVerilog ALU match `Oracle` bit-for-bit.

## 4. Dual-Port Register File and FPGA Memory Synthesis

[Chapter 2](02_isa_and_binary_arithmetic.md#program-counter-hardwired-zero-and-abi-roles) defined the processor's 32 architectural integer registers (`x0`–`x31`) with `x0` permanently zero and `x1`–`x31` writable.
Turning that contract into silicon pairs [Chapter 1](01_digital_silicon_and_fpga_architecture.md)'s clocked writes and duplicated `2R1W` LUT-RAM banks with combinational `x0` read guards.

### Dual-Port Read, Clocked Write, and Hardwired Zero

Every RV32I arithmetic or store instruction can read up to two source registers (`rs1`, `rs2`) and commit one result (`rd`) within a single cycle.
[`regfile.sv`](../rtl/core/regfile.sv) therefore exposes two independent 5-bit read addresses (`rs1`, `rs2`) driving combinational outputs (`rdata1`, `rdata2`), alongside one clocked write port (write enable `we`, destination index `rd`, and write data `wdata`).

By design, [`regfile.sv`](../rtl/core/regfile.sv) omits combinational write-through forwarding from `wdata` directly to `rdata1` or `rdata2`.
In a single-cycle `addi x1, x1, 1` path (`rdata1 -> ALU -> wdata`), forwarding `wdata` back into `rdata1` would close a combinational loop inside one cycle.
Keeping reads strictly **read-before-write** breaks that loop so the ALU always adds `1` to the pre-edge value of `x1` and `always_ff` commits the sum at `posedge clk`.

Stage `addi x1, x1, 1` or a write targeting `x0` in the explorer, observe combinational reads before the edge, and click `Tick Rising Edge` to commit synchronous state:

<RegfileExplorer />

Inside module [`regfile`](../rtl/core/regfile.sv#L35-L63), one `always_ff @(posedge clk)` block guards writes to nonzero destinations (`rd != 5'd0`), while `always_comb` resolves `x0` to `32'd0` on both read ports:

<!-- book-sync: REG_ZERO..regfile_read -->
<<< @/systems/brain/rtl/core/regfile.sv#L46-L61

Because `REG_ZERO = 5'd0` blocks writes to slot 0 and muxes reads of slot 0 to `32'd0`, register `x0` stays immutably zero under every legal or faulty write attempt.

### FPGA Lookup-Table RAM vs. Flip-Flop Arrays

[`regfile.sv`](../rtl/core/regfile.sv) omits a bulk active-low reset port (`rst_n`, where `_n` marks active-low reset triggered at `0`), matching RISC-V hardware initialized by startup code.
As [Chapter 1](01_digital_silicon_and_fpga_architecture.md#complete-configurable-logic-tile-anatomy) showed, grouping four LUT4s inside a tile builds a 16×4 simple one-write, one-read (`1W1R`) `RAM16SDP4` cell with combinational reads and zero bulk reset pin.
Duplicating two `RAM16SDP4` banks sharing one write port supplies `rs1` and `rs2` simultaneously with zero extra read latency:

| Register Storage Implementation | Gowin FPGA Primitives Used | Read Timing | Bulk Reset Support | Tradeoff Summary |
| :--- | :--- | :--- | :--- | :--- |
| **Flip-Flop Array** (`always_ff` with `rst_n`) | Discrete 1-bit DFFs + wide LUT4 read muxes | Combinational (`0` cycles) | Instant hardware clear | High logic and routing area |
| **Distributed LUT-RAM** (no bulk reset) | Four LUT4s per `RAM16SDP4` (16×4 `1W1R`), duplicated for `2R` | Combinational (`0` cycles) | Firmware-initialized | Compact fabric area, zero read wait |
| **Block RAM** (hardened BSRAM tile) | Dedicated 6T SRAM blocks | Synchronous (`1` clock cycle) | Initialized or cleared via loop | Saves LUTs, breaks single-cycle reads |

Trace how one shared write port broadcasts simultaneously into two duplicated 16-primitive `RAM16SDP4` read banks so both operands read in zero cycles:

```mermaid
flowchart TD
    WP["Shared Write Port<br/>we && rd != 0, rd, wdata"]
    BA["Bank A: 2x8 RAM16SDP4<br/>rs1 depth + 8x4b slices"]
    BB["Bank B: 2x8 RAM16SDP4<br/>rs2 depth + 8x4b slices"]
    WP --> BA
    WP --> BB
    BA --> MA["MUX2_LUT5..7<br/>1-of-2 depth select"]
    BB --> MB["MUX2_LUT5..7<br/>1-of-2 depth select"]
    MA --> RA(["rdata1"])
    MB --> RB(["rdata2"])
```

Across 32 registers (two 16-entry depths) by eight 4-bit slices, `synth_gowin` maps the duplicated read banks to 32 `RAM16SDP4` primitives and shallow `MUX2_LUT5`..`MUX2_LUT7` trees.
Hardened BSRAM tiles, by contrast, add a one-cycle synchronous read delay, so we reserve them for instruction and data memories when we assemble the full processor memory system in a later chapter.

**Takeaway**: Guarding synchronous writes with `we && (rd != 5'd0)`, keeping reads strictly pre-edge, and omitting bulk register-file reset lets FPGA synthesis map `x1`–`x31` onto duplicated `RAM16SDP4` LUT-RAM banks without combinational loops.

## 5. Immediate Bit-Slice Wiring and Sequential Verification

ALU instructions, memory offsets, and branch targets frequently replace the second register `rdata2` with a constant embedded inside the 32-bit instruction word.
Extracting that constant in parallel with register reads requires zero arithmetic gates—only pure bit-slice wiring into one opcode multiplexer.

### Wiring Five RISC-V Immediate Formats in Hardware

[Chapter 2](02_isa_and_binary_arithmetic.md#widening-narrow-signed-and-unsigned-integers) proved why copying top sign bit $b_{k-1}$ across upper bits preserves exact two's-complement value, and [Chapter 2](02_isa_and_binary_arithmetic.md#bitfield-layouts-and-offset-reach) mapped all six RISC-V instruction formats.
In hardware, [`imm_gen.sv`](../rtl/core/imm_gen.sv) replicates `insn[31]` across upper wires using SystemVerilog's `{N{bit}}` replication syntax and permutes each format's payload slices directly to the output:

| Format | Opcodes (`Bits 6..0`) | Sign Fan-Out (`Bit 31`) | Payload Wire Mapping (`insn -> imm`) | Low-Bit Rule |
| :---: | :--- | :--- | :--- | :--- |
| **I-Type** | `LOAD` (`0x03`), `OP-IMM` (`0x13`), `JALR` (`0x67`) | `Bits 31..12` (20 copies) | `Bits 31..20 -> Bits 11..0` | Direct bit 0 |
| **S-Type** | `STORE` (`0x23`) | `Bits 31..12` (20 copies) | `Bits 31..25 -> Bits 11..5`, `Bits 11..7 -> Bits 4..0` | Direct bit 0 |
| **B-Type** | `BRANCH` (`0x63`) | `Bits 31..12` (20 copies) | `Bit 7 -> Bit 11`, `Bits 30..25 -> Bits 10..5`, `Bits 11..8 -> Bits 4..1` | `Bit 0 = 1'b0` |
| **U-Type** | `LUI` (`0x37`), `AUIPC` (`0x17`) | Already at top bit | `Bits 31..12 -> Bits 31..12` | `Bits 11..0 = 12'd0` |
| **J-Type** | `JAL` (`0x6F`) | `Bits 31..20` (12 copies) | `Bits 19..12 -> Bits 19..12`, `Bit 20 -> Bit 11`, `Bits 30..21 -> Bits 10..1` | `Bit 0 = 1'b0` |
| **Other** | `OP`, `SYSTEM`, reserved | `—` | `default -> 32'd0` | Zeroed safely |

Decoding `opcode = insn[6:0]` directly inside [`imm_gen.sv`](../rtl/core/imm_gen.sv) runs in parallel with the upcoming main instruction decoder instead of waiting behind it on the critical path.

Switch between I, S, B, U, and J formats and toggle sign `Bit 31` in the wire router to trace every bit slice into the 32-bit `imm` output:

<ImmediateWireRouter />

Inside [`imm_decode`](../rtl/core/imm_gen.sv#L52-L74), pre-assigning `imm = 32'd0;` ahead of `case (opcode)` ensures non-immediate and reserved opcodes synthesize purely combinational multiplexers without inferred latches:

<!-- book-sync: imm_decode -->
<<< @/systems/brain/rtl/core/imm_gen.sv#L52-L74

Because the sign wire sits uniformly at `insn[31]` across every immediate format, hardware drives all five slice buses simultaneously in copper and selects among them with one shallow lookup mux.

### Clocked Testbench and Oracle Lockstep Verification

To verify [`regfile.sv`](../rtl/core/regfile.sv) and [`imm_gen.sv`](../rtl/core/imm_gen.sv) together under Verilator (`-Wall`), [`regfile_imm_top.sv`](../tb/regfile_imm_top.sv) wraps both modules for [`test_regfile_imm.py`](../tb/test_regfile_imm.py).
Extending Section 3's combinational testbench into clocked time, [`test_regfile_imm.py`](../tb/test_regfile_imm.py) launches a 20 ns (50 MHz) Cocotb `Clock` coroutine (`CLK_PERIOD_NS = 20`) and checks both **pre-edge** stability and **post-edge** capture:

<!-- book-sync: test_regfile_write_enable_and_edge_timing['dut.rf_rs1.value = WRITE_TEST_REG'..'assert post_edge == PAT_X5_NEW'] -->
<<< @/systems/brain/tb/test_regfile_imm.py#L286-L299

Automated Cocotb tests in `make -C systems/brain/tb MODULE=test_regfile_imm` exercise every invariant across three groups:
1. **Hardwired Zero & Register Isolation**: Confirms `x0` ignores `we = 1` writes, `x1`–`x31` retain distinct patterns without address aliasing, and dual read ports handle matching or distinct indices.
2. **Pre-Edge Isolation & Shadow Lockstep**: Verifies `we = 0` holds state, staged `wdata` stays invisible before `posedge rf_clk`, and 500 random cycles match Python before and after every edge.
3. **Immediate Boundaries & Oracle Equivalence**: Tests negative/positive extremes across all five formats, checks non-immediate/reserved opcodes after all-ones inputs (zero latch retention), and compares 500 randomized instructions against [`Oracle`](../sim/oracle.py#L373-L819).

For `Oracle` lockstep, byte memory operations (`LB`, `SB`) test unaligned and boundary 12-bit offsets without word-alignment traps, while writeback checks target non-zero `rd`.
Similarly, `JALR`, `BRANCH`, and `JAL` check `Oracle.step()` on 4-byte-aligned targets, because [`Oracle._jump_to`](../sim/oracle.py#L609-L617) traps 2-byte offsets under 32-bit instruction alignment while `isa.decode_imm` checks all immediate bits (including 2-byte offsets).
Finally, running Yosys (`synth_gowin -top regfile` and `synth_gowin -top imm_gen` with `check -assert`) confirms zero latches across both designs and verifies that [`regfile.sv`](../rtl/core/regfile.sv) maps directly to `RAM16SDP4` distributed LUT-RAM primitives.

**Takeaway**: Pure bit-slice routing extracts all five RISC-V immediates with zero arithmetic gates, while pre-edge/post-edge Cocotb clocking, `Oracle` lockstep, and Yosys synthesis confirm sequential correctness and clean FPGA mapping.

## Key Ideas

Core mental models and hardware invariants across the processor arithmetic datapath and register file:

- **Why FPGAs ship carry spines**: Custom silicon builds $O(\log N)$ lookahead trees, whereas Gowin FPGAs pack two adder bits per CLS (6 bits per CFU) along hardwired carry multiplexers that bypass the programmable switch matrix between adjacent bits.
- **One 33-bit adder/subtractor**: Toggling `is_sub` reuses one carry spine for `ADD`, `SUB`, `SLTU` (`~carry_out`), and `SLT` (`sum[31] ^ signed_overflow`).
- **Mirror-reversible barrel shifter**: Five power-of-two stages cut shifter area from 992 to 160 switches, and outer bit-reversal crossovers reuse that right-shift cascade for `SLL`.
- **Operation encoding alignment**: Setting `op = {alt, funct3}` lets one latch-free `case` multiplexer unify all ten RV32I ALU operations while `zero = (result == 32'd0)` feeds branch checks directly.
- **Read-before-write register file & LUT-RAM**: Omitting combinational write-through prevents same-cycle feedback loops, and omitting bulk register-file reset lets FPGA synthesis map `x1`–`x31` onto duplicated `RAM16SDP4` LUT-RAM banks.
- **Zero-gate immediate extraction**: Replicating `insn[31]` and routing format-specific slices in parallel with main instruction decoding extracts all five RISC-V immediates in a single shallow multiplexer.

## Check Your Understanding

Verify your grasp of each mechanism and tradeoff by answering these questions and checking the linked section:

1. Why does a dedicated Gowin CFU carry chain outperform a switch-matrix-routed LUT4 carry-lookahead tree at 32 bits even though lookahead has $O(\log N)$ gate depth? ([Mapping Adders onto Gowin FPGA Logic Tiles](#mapping-adders-onto-gowin-fpga-logic-tiles))
2. How does a single 33-bit adder/subtractor distinguish unsigned `SLTU` (`~carry_out`) from signed `SLT` (`sum[31] ^ V`) without extra magnitude comparators? ([Signed Comparison and Overflow Correction](#signed-comparison-and-overflow-correction))
3. How does a single 5-stage right-shift cascade execute logical left shifts (`SLL`) without duplicating the 160 shift multiplexers? ([Shared Shifter with Bit Reversal](#shared-shifter-with-bit-reversal))
4. Why would adding combinational write-through forwarding from `wdata` to `rdata1` inside `regfile.sv` break a single-cycle `addi x1, x1, 1` instruction? ([Dual-Port Read, Clocked Write, and Hardwired Zero](#dual-port-read-clocked-write-and-hardwired-zero))
5. Why does `regfile.sv` omit a bulk hardware `rst_n` signal, and how does that choice change FPGA synthesis? ([FPGA Lookup-Table RAM vs. Flip-Flop Arrays](#fpga-lookup-table-ram-vs-flip-flop-arrays))
6. Why does `imm_gen.sv` decode `insn[6:0]` directly and pre-assign `imm = 32'd0;` ahead of `case (opcode)`? ([Wiring Five RISC-V Immediate Formats in Hardware](#wiring-five-risc-v-immediate-formats-in-hardware))
