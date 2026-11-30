# Chapter 2 Combinational and Sequential Logic

Chapter 1 defined the **Instruction Set Architecture**, or ISA, as an instruction-by-instruction contract implemented in [`oracle.py`](../sim/oracle.py).
Turning that sequential Python specification into silicon begins with circuits whose outputs depend solely on their present inputs, with zero stored history.
This first half of the chapter builds the 32-bit combinational **Arithmetic Logic Unit**, or ALU, in [`alu.sv`](../rtl/core/alu.sv) and verifies it in [`test_alu.py`](../tb/test_alu.py).

## 1. Stateless Combinational Circuits

Every logic signal inside `brain` travels along copper tracks carrying either low voltage (0 V) for binary 0 or supply voltage ($V_{\text{DD}}$) for binary 1.
Gate outputs need time to settle after inputs change, so a processor cannot read a wire mid-transition.
Hardware therefore separates stateless gate networks that continuously recompute from clocked memory elements that capture settled outputs on discrete ticks.
This first half of the chapter designs the stateless gate networks.

### MOSFET Switches and CMOS Gates

A **combinational circuit** wires voltage-controlled switches whose steady output depends strictly on present input voltages, never on past values.
Inside digital chips, each switch is a **Metal-Oxide-Semiconductor Field-Effect Transistor** (**MOSFET**) arranged in complementary pull-up and pull-down teams (**Complementary Metal-Oxide-Semiconductor**, or CMOS).
An **nMOS** transistor connects an output wire down to ground (GND, 0 V) when its control input (**gate**) is HIGH (1).
A **pMOS** transistor connects upward to supply $V_{\text{DD}}$ (1) when its gate is LOW (0).

Wiring pMOS pull-ups above output wire `Y` and nMOS pull-downs below builds three physical **inverting primitive** gates:
- **NOT Gate (Inverter, 2 Transistors)**: One pMOS pulls output `Y` HIGH when `a = 0`, and one nMOS pulls LOW when `a = 1`, flipping 0 and 1.
- **NAND Gate (4 Transistors)**: Two parallel pMOS transistors pull HIGH if either input is 0, while two series nMOS transistors pull LOW only when both equal 1 (`~(a & b)`).
- **NOR Gate (4 Transistors)**: Two series pMOS transistors pull HIGH only when both inputs equal 0, while two parallel nMOS transistors pull LOW if either equals 1 (`~(a | b)`).

Because single CMOS stages naturally invert, non-inverting gates and compound selectors are **composite circuits** built by cascading inverting primitives or combining static pull-up/pull-down networks:

| Gate | Static CMOS Construction | Transistors |
| :--- | :--- | :---: |
| **AND** | Four-transistor NAND stage followed by a two-transistor inverter (`a = 1` and `b = 1`) | 6 |
| **OR** | Four-transistor NOR stage followed by a two-transistor inverter (`a = 1` or `b = 1`) | 6 |
| **Exclusive-OR** (**XOR**) | Complementary static CMOS gate pulling `Y = 1` when `a != b` | 12 |
| **2-to-1 Multiplexer** (**MUX**) | Static CMOS selector routing `a` when `sel = 0` or `b` when `sel = 1` | 12 |

Each conducting channel resists current (**resistance**, $R$), while each transistor output (**drain**, capacitance $C_d$) plus output wire stores electric charge on **load capacitance** $C_{\text{load}}$.
Because series channels force current through one switch after another, their resistances add ($R_{\text{total}} = R_1 + \dots + R_k$); because parallel drains share node `Y`, their capacitances add ($C_{\text{total}} = C_1 + \dots + C_k$).
Higher resistance slows current while larger capacitance holds more charge, so switching delay scales with $R_{\text{total}} \times C_{\text{total}}$.
That first-order lumped model assumes uniform per-transistor $R$ and $C_d$ directly at node `Y` (neglecting wire and internal stack-node capacitances).
The number of inputs wired into one gate stage is its **fan-in** $k$ (for instance, $k = 2$ on a 2-input NAND).

<CmosGateVisualizer />

Clicking `NOT`, `NAND` (including fan-in `k = 2..4`), `NOR`, and `AND` in the CMOS visualizer above contrasts one-stage inverting primitives against two-stage composite AND.

### Fan-In Scaling and Critical Paths

Extending a single NAND or NOR stage to fan-in $k$ stacks $k$ series transistors ($R_{\text{total}} = k R$).
It also hangs $k + 1$ drains on node `Y`: all $k$ parallel transistors plus the output transistor of the series stack ($C_{\text{total}} = (k + 1) C_d$).
Doubling fan-in from $k = 2$ to $k = 4$ doubles resistance ($2R \to 4R$) and lifts drain count from $3 C_d$ to $5 C_d$.
Under that lumped RC approximation, worst-case delay jumps from $6 R C_d$ to $20 R C_d$ ($3.33\times$), and real internal stack capacitances steepen wide fan-in even further.
Chaining stages from inputs to output `y` creates competing signal paths whose slowest end-to-end chain sets **propagation delay** ($t_{\text{pd}}$) along the **critical path**.

<MuxCriticalPathDiagram />

This discrete four-gate 2-to-1 MUX uses one inverter, two ANDs, and one OR, totaling $2 + 6 + 6 + 6 = 20$ transistors across two-stage CMOS gates.
The `~sel & a` path crosses three gate stages while `sel & b` crosses two.
Even when `sel = 1` selects the faster `b` data branch, the three-stage `~sel & a` branch (dashed red) remains the structural critical path setting $t_{\text{pd}}$.

### Mapping Logic onto the FPGA Fabric

Instead of fabricating custom silicon masks for every gate, our Gowin GW2A **Field-Programmable Gate Array**, or FPGA, tiles four subsystems on one die:
- **Configurable Logic Tiles**: Identical cells arranged in columns, each combining 4-input lookup tables (**LUT4s**), local multiplexers (`MUX2_LUT5`..`MUX2_LUT8` merging 5..8 inputs inside the tile), hardwired carry logic, and 1-bit registers.
- **Programmable Routing Switch Matrix**: Copper routing channels meeting at **switch-matrix** junction boxes configured by **Static Random-Access Memory** (**SRAM**) bits, adding multi-nanosecond wire delay per inter-tile hop.
- **Hardened Memory, Multiplier, and Clock Blocks**: Dedicated **Block Random-Access Memory** (**BRAM**) arrays, 18x18 hardware multipliers, and a global clock-synthesis network.
- **Perimeter I/O Banks**: Programmable pin buffers framing the die edge to drive circuit-board traces.

<FpgaFabricMatrixDiagram />

Switching between `Inter-Tile Switch-Matrix Route` and `Intra-Tile Local Merge` shows why keeping related logic inside one tile avoids slow switch-matrix hops.
Each LUT4 stores a 16-row truth table in 16 SRAM bits and feeds inputs `I3..I0` into a 16-to-1 multiplexer to read out `F` in one fixed lookup pass.
For five inputs, `MUX2_LUT5` uses the fifth wire as a 2-to-1 selector between two LUT4 cells in the same tile (`MUX2_LUT6`..`MUX2_LUT8` cascade up to eight inputs locally).
Consequently, a 24-transistor 3-input odd-parity XOR (two cascaded 12-transistor XOR gates) and a 6-transistor AND gate each fit in one LUT4 with identical lookup latency.

<FpgaLutVisualizer />

Switching across `2-Input AND`, `2-Input XOR`, `2-to-1 MUX`, and `3-Input Odd Parity` shows how circuits spanning 6 to 24 CMOS transistors compile onto one uniform LUT4 lookup cell.

### Combinational Logic in SystemVerilog

SystemVerilog models combinational wires using the 4-state `logic` type (`0`, `1`, unknown `X`, and undriven `Z`), ordered MSB-first as `logic [31:0]` for Bits 31..0.
Exact bit-width constants use `<width>'<base><value>` notation, such as `1'b0` for a 1-bit binary zero or `32'd0` for a 32-bit decimal zero.
Simple wire equations use **continuous assignment** (`assign`) alongside the inline ternary multiplexer (`assign y = sel ? b : a;`, matching our four-gate 2-to-1 MUX).
Multi-branch conditional hardware uses an `always_comb` block with immediate `=` assignments so synthesis compilers build stateless gates.

Leaving an output unassigned along any branch inside `always_comb` creates an **inferred latch**.
For example, `always_comb if (en) y = a;` leaves `y` unassigned when `en = 0`, forcing the compiler to insert a **level-sensitive** memory cell that freezes its old output.
Assigning an explicit default at the top of `always_comb` (`y = 1'b0;`) and closing every `case` with `default:` eliminates latches completely.

[`alu.sv`](../rtl/core/alu.sv) declares five ports matching the 32-bit Base Integer (**RV32I**) datapath: operands `a` and `b`, selector `op`, `result`, and a 1-bit `zero` flag.
Exposing `zero` directly lets branch logic test equality without a separate comparator.

<!-- book-sync: alu["module alu".."ALU module port list"] -->
<<< @/systems/brain/rtl/core/alu.sv#L30-L36

This stateless contract fixes all external pins before we design the adder, shifter, and bitwise bank inside.

## 2. Binary Adders and Carry Propagation

Addition drives address offsets, loop increments, subtraction, and ordered comparisons inside every instruction.
Mapping addition onto gates exposes why serial carry chaining slows wide words and how lookahead trees and FPGA carry spines overcome that bottleneck.

### Half Adders and Full Adders

To keep boolean gate algebra separate from integer $+$, this chapter writes $\cdot$ for AND, $\lor$ for OR, and $\oplus$ for XOR.
Adding two single bits $a_0$ and $b_0$ produces a 2-bit integer sum in $\{0, 1, 2\}$, which a **half adder** computes via sum $s_0 = a_0 \oplus b_0$ and outgoing carry $c_1 = a_0 \cdot b_0$.
Chapter 1's *Binary Addition and Carry Propagation* proved that every higher column $i$ adds three bits obeying $a_i + b_i + c_i = s_i + 2c_{i+1} \in \{0, 1, 2, 3\}$.
A 3-input **full adder** is the gate circuit implementing that single-column identity:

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

Sum bit $s_i$ computes the 3-input odd-parity XOR, while $c_{i+1}$ asserts when both $a_i$ and $b_i$ equal 1 or when one equals 1 alongside incoming $c_i = 1$:

$$s_i = a_i \oplus b_i \oplus c_i, \qquad c_{i+1} = (a_i \cdot b_i) \lor (c_i \cdot (a_i \oplus b_i))$$

Setting $a_i = b_i = c_i = 1$ yields $s_i = 1 \oplus 1 \oplus 1 = 1$ and $c_{i+1} = (1 \cdot 1) \lor (1 \cdot 0) = 1$, matching $1 + 1 + 1 = 3$.

<HalfFullAdderDiagram />

Toggling $a_i$, $b_i$, and $c_i$ shows one XOR and one AND building a half adder, while two half adders plus an OR gate build a full adder.

### Ripple-Carry Delay Scaling

Wiring outgoing carry $c_{i+1}$ of Bit $i$ into Bit $i+1$ builds an $N$-bit **ripple-carry adder**.
That chain minimizes transistor count, yet every upper column must wait for its right-hand carry wire to settle.

Testing `0xFFFF_FFFF + 1` reveals the worst-case critical path across 32 columns.
Column 0 holds $a_0 = b_0 = 1$, emitting $c_1 = 1$, while columns 1 through 31 each hold $a_i = 1$ and $b_i = 0$.
That single carry ripples serially through every column from 1 up to 31, flipping every sum bit from 1 to 0.
With one full adder taking time $t_{\text{FA}}$, worst-case delay scales linearly as $t_{\text{ripple}} \approx N \, t_{\text{FA}}$ ($O(N)$).
Because every bit must settle before the next clock tick captures the sum, an illustrative $t_{\text{FA}} = 0.3\text{ ns}$ makes a 32-bit ripple take about $9.6\text{ ns}$, capping the clock near 100 MHz.

<RippleCarryVisualizer />

Switching between `Worst-Case Ripple (15 + 1)` and `Equal-Bit Halt (12 + 12)` contrasts a 4-stage carry chain against columns whose equal input bits (`0 + 0` or `1 + 1`) never forward a carry, settling in $2 \times t_{\text{FA}}$.

### Carry Generate and Propagate Lookahead

Eliminating that serial wait asks a local question at every column before $c_i$ arrives: can Bit $i$ predict its effect on a carry solely from $a_i$ and $b_i$?
Chapter 1 grouped every column total of 2 or 3 together as emitting a carry out.
Lookahead splits that outcome by cause into three mutually exclusive roles decided from $a_i$ and $b_i$ alone:
- **Carry Generate ($G_i = a_i \cdot b_i$)**: When $a_i = 1$ and $b_i = 1$, column $i$ originates outgoing carry $c_{i+1} = 1$ regardless of $c_i$.
- **Carry Propagate ($P_i = a_i \oplus b_i$)**: When exactly one of $a_i$ or $b_i$ equals 1, column $i$ forwards incoming carry $c_i$ unchanged to $c_{i+1}$.
- **Carry Kill ($G_i = P_i = 0$)**: When $a_i = 0$ and $b_i = 0$, column $i$ absorbs any incoming carry and forces $c_{i+1} = 0$.

Those flags turn column carry-out into the boolean recurrence $c_{i+1} = G_i \lor (P_i \cdot c_i)$ starting from $c_0$.
Unrolling that recurrence from $c_0$ across four bits computes all four carries directly from primary inputs without waiting for ripple wires.
For Bit 0, $c_1 = G_0 \lor (P_0 \cdot c_0)$ settles directly.
Substituting $c_1$ into $c_2 = G_1 \lor (P_1 \cdot c_1)$ yields a two-level sum of products:

$$c_2 = G_1 \lor (P_1 \cdot G_0) \lor (P_1 \cdot P_0 \cdot c_0)$$

Substituting $c_2$ into Bit 2 gives $c_3$ in the same two gate levels:

$$c_3 = G_2 \lor (P_2 \cdot G_1) \lor (P_2 \cdot P_1 \cdot G_0) \lor (P_2 \cdot P_1 \cdot P_0 \cdot c_0)$$

Repeating one last substitution for Bit 3 resolves group carry-out $c_4$ simultaneously:

$$c_4 = G_3 \lor (P_3 \cdot G_2) \lor (P_3 \cdot P_2 \cdot G_1) \lor (P_3 \cdot P_2 \cdot P_1 \cdot G_0) \lor (P_3 \cdot P_2 \cdot P_1 \cdot P_0 \cdot c_0)$$

Adding 4-bit `1011` (11) and `0101` (5) with $c_0 = 0$ shows all four carries resolving together.
Column 0 holds $a_0 = b_0 = 1$ so $G_0 = 1$, while columns 1 through 3 hold one 1 each so $P_1 = P_2 = P_3 = 1$.
Every lookahead equation reduces to a term originating at $G_0$, giving $c_1 = G_0 = 1$ and $c_2 = P_1 \cdot G_0 = 1$.
The upper columns follow identically with $c_3 = P_2 \cdot P_1 \cdot G_0 = 1$ and $c_4 = P_3 \cdot P_2 \cdot P_1 \cdot G_0 = 1$.
All four carries arrive in the same two gate levels, and $s_i = P_i \oplus c_i$ gives `0000` with carry-out 1 ($11 + 5 = 16$).

Flat unrolling to 32 bits needs a 33-input gate, so the RC fan-in law from *Fan-In Scaling and Critical Paths* makes it slower than a ripple adder.
Instead, for any width $N \ge 4$ that is a multiple of 4, a **hierarchical carry-lookahead adder** (**CLA**) caps gate fan-in at five inputs using a three-phase tree.
The core insight is self-similarity: an entire 4-bit leaf block behaves just like one wide column.
It either originates a carry on its own ($G^*_k$), forwards a carry entering its bottom boundary ($P^*_k$), or kills it:

$$P^*_k = P_{4k+3} \cdot P_{4k+2} \cdot P_{4k+1} \cdot P_{4k}$$

$$G^*_k = G_{4k+3} \lor (P_{4k+3} \cdot G_{4k+2}) \lor (P_{4k+3} \cdot P_{4k+2} \cdot G_{4k+1}) \lor (P_{4k+3} \cdot P_{4k+2} \cdot P_{4k+1} \cdot G_{4k})$$

Because $(G^*_k, P^*_k)$ obey the exact same recurrence as single bits, the identical 4-input lookahead equations apply one level up with blocks replacing bits.
Walking a 16-bit adder (depth $L = \lceil \log_4 16 \rceil = 2$) shows all three phases end to end:
1. **Phase 1 (Leaf Flags and Group Summaries)**: Every column computes $(G_i, P_i)$ in parallel, and each of the four 4-bit blocks exports $(G^*_k, P^*_k)$ upward.
2. **Phase 2 (Root and Intra-Block Carries)**: The root lookahead unit resolves block boundary carries $c_4, c_8, c_{12}, c_{16}$ directly from $c_0$ using $(G^*_k, P^*_k)$, then each block resolves its three internal carries in parallel from its arriving $c_{4k}$.
3. **Phase 3 (Parallel Sum Ladder)**: Every column already holds $P_i$, so all 16 columns compute $s_i = P_i \oplus c_i$ simultaneously in one final XOR gate stage.

Scaling to 32 bits ($L = \lceil \log_4 32 \rceil = 3$) adds just one middle level: eight leaf blocks feed two 16-bit groups $(G^{**}_0, P^{**}_0)$ and $(G^{**}_1, P^{**}_1)$, and the root resolves $c_{16}$ first before carries fan down.

Counting bounded-fan-in gate levels from inputs to top sum bit compares both adders fairly.
A ripple adder pays 1 level for $P_i, G_i$, then $N - 1$ two-level carry hops, and 1 final XOR, totaling $T_{\text{ripple}}(N) = 2N$ gate delays.
A 4-way CLA tree of depth $L = \lceil \log_4 N \rceil$ pays 1 leaf level, $2L - 1$ two-level passes ($L - 1$ up, $L$ down), and 1 final XOR.
Adding those stages gives total delay $T_{\text{CLA}}(N) = 4\lceil \log_4 N \rceil$ gate delays.
Lookahead buys that $O(\log N)$ speedup with extra lookahead gates and wiring growing in proportion to $N$:

| Word Width $N$ | Ripple Delays ($2N$) | 4-Way CLA ($4\lceil \log_4 N \rceil$) | Speedup |
| :---: | :---: | :---: | :---: |
| 4 bits | 8 stages | 4 stages | $2.0\times$ |
| 16 bits | 32 stages | 8 stages | $4.0\times$ |
| 32 bits | 64 stages | 12 stages | $5.3\times$ |

<CarryLookaheadTreeVisualizer />

Testing `Full Tree Carry (0xFFFF + 1)` traces all three phases top to bottom.
Phase 1 exports $G^*_0 = 1$ alongside $P^*_1 = P^*_2 = P^*_3 = 1$.
Phase 2 asserts $c_4 = c_8 = c_{12} = c_{16} = 1$, and Phase 3 computes $s_i = P_i \oplus c_i$.

### Dedicated Carry Chains on FPGA Fabric

Custom silicon chips route $O(\log N)$ lookahead buses over dedicated metal, whereas an FPGA's programmable switch matrix imposes slow SRAM switch hops that erase lookahead gains.
In SystemVerilog, hardware designers simply write `a + b`.
The synthesis tool **Yosys** maps `+` onto **Gowin carry slices**, which **place-and-route** (assigning tiles and switch-matrix wires) stacks into one vertical column.
Vendor manuals label those slices ALU cells, though they are unrelated to the full ALU built in this chapter.
Four hardware pieces cooperate inside that column:
- **Switch-Matrix Operand Delivery**: General routing channels deliver `a` and `b` into all $N$ slices simultaneously (one entry delay $t_{\text{route\_in}}$), while a dedicated feed supplies `CIN[0]`.
- **Per-Slice Lookup Logic**: Each slice's lookup cells compute local $P_i = a_i \oplus b_i$ and $G_i = a_i \cdot b_i$ in parallel in one lookup pass ($t_{\text{LUT}}$).
- **Dedicated Copper Carry Spine**: A hardwired carry multiplexer (`COUT = P_i ? CIN : G_i`) implements *Carry Generate and Propagate Lookahead*'s recurrence $c_{i+1} = G_i \lor (P_i \cdot c_i)$ and sends `COUT` up direct intra-column copper ($t_{\text{carry}}$ per bit).
- **Parallel Sum and Exit Slice**: Each slice pairs a local XOR gate (`sum[i] = P_i ^ CIN`, delay $t_{\text{XOR}}$), and one dummy top slice (`a = 0, b = 0`) routes `COUT[N-1]` to exit tracks ($t_{\text{route\_out}}$).

Each intra-column copper hop $t_{\text{carry}}$ is tens of picoseconds—roughly 10 to 20 times faster than one switch-matrix junction ($t_{\text{switch}}$)—while $t_{\text{route\_in}}$ and $t_{\text{route\_out}}$ together cost roughly two $t_{\text{switch}}$ hops:

$$T_{\text{FPGA-adder}}(N) = t_{\text{route\_in}} + t_{\text{LUT}} + N \, t_{\text{carry}} + t_{\text{XOR}} + t_{\text{route\_out}}$$

With $t_{\text{switch}} \approx 15\,t_{\text{carry}}$, 32 copper carry hops cost about $32\,t_{\text{carry}}$, whereas six switch-matrix hops in a multi-level LUT4 tree already cost $90\,t_{\text{carry}}$.

<FpgaCarryChainVisualizer />

Toggling `CIN[0]` and input bits in the FPGA carry-chain diagram traces boundary switch-matrix routing around zero-switch-hop $P_i$/$G_i$ LUTs, the copper carry spine, and local XOR sum gates.
In summary, ripple carry exposes the bottleneck, lookahead solves it on custom silicon, and dedicated carry spines solve it in [`alu.sv`](../rtl/core/alu.sv) on FPGA fabric.

## 3. Unified Subtraction and Comparisons

Supporting `SUB`, signed `SLT`, and unsigned `SLTU` needs neither a separate subtractor nor separate magnitude comparators.
Extending our 32-bit adder by one carry-in bit and one extra top output bit performs addition, subtraction, and both RISC-V comparisons on one datapath.

### Shared Adder and Subtractor Datapath

Chapter 1 proved that negating a 32-bit two's-complement word inverts every bit and adds one: $-b \equiv \bar{b} + 1 \pmod{2^{32}}$.
Hardware therefore toggles one control bit `is_sub` to invert `b` (`b_eff = is_sub ? ~b : b`) and injects `is_sub` into Bit 0's carry-in.

In SystemVerilog, braces `{hi, lo}` concatenate wires end to end.
Padding both operands with one top zero bit (`{1'b0, a}` and `{1'b0, b_eff}`) preserves Bit 31's carry-out inside Bit 32 via `{carry_out, sum} = {1'b0, a} + {1'b0, b_eff} + {32'd0, is_sub}`.
When `is_sub` equals 0 (`ADD`), the chain evaluates `a + b + 0`.
When `is_sub` equals 1 (`SUB`, `SLT`, or `SLTU`), the exact same Gowin carry spine (plus one exit carry slice) evaluates `a + ~b + 1`.

<AdderSubtractorMuxDiagram />

Switching `is_sub` between `0` and `1` in the datapath schematic above shows one wire steering both the inversion multiplexer and Bit-0 carry-in together.

### Unsigned Comparison from Carry Out

Unsigned comparison `SLTU` must return 1 when unsigned `a < b`, and 0 otherwise.
Our shared 33-bit subtractor produces that 1-bit output `lt_unsigned` simply by inverting Bit 32 (`lt_unsigned = ~carry_out`).
Chapter 1's *Unified Addition, Negation, and Subtraction* proved that bitwise inversion obeys $\bar{b} = (2^{32} - 1) - b$ on 32 bits.

Substituting $\bar{b}$ into the exact 33-bit integer sum yields one integer identity before truncation:

$$S_{33} = a + \bar{b} + 1 = a + (2^{32} - 1 - b) + 1 = 2^{32} + (a - b)$$

Since $a - b \in [-(2^{32} - 1), +(2^{32} - 1)]$, exact sum $S_{33}$ lies in $[1, 2^{33} - 1]$ and splits cleanly across threshold $2^{32}$:
- **No Borrow ($a \ge b$)**: Since $a - b \ge 0$, we have $S_{33} \ge 2^{32}$, forcing Bit 32 (`carry_out`) to 1 and `lt_unsigned = ~carry_out = 0`.
- **Borrow Required ($a < b$)**: Since $a - b < 0$, we have $S_{33} < 2^{32}$, leaving Bit 32 (`carry_out`) at 0 and `lt_unsigned = ~carry_out = 1`.

Testing `a = 0`, `b = 1` confirms $\bar{1} = 2^{32} - 2$ (`0xFFFF_FFFE`), so $S_{33} = 2^{32} - 1$, giving `carry_out = 0` and `lt_unsigned = 1`.
Testing equal operands `a = 5`, `b = 5` gives $S_{33} = 2^{32}$, setting `carry_out = 1` and `lt_unsigned = 0`.

<UnsignedBorrowThresholdDiagram />

Switching between `0 vs 1 (Borrow)` and `5 vs 5 (Equal)` on the scaled number line above shows Bit 32 flipping at $2^{32}$.

### Signed Comparison and Overflow Correction

Signed comparison `SLT` treats `a` and `b` as two's-complement integers and drives `lt_signed` (1 when signed $a < b$, and 0 otherwise).
Naively reading the wrapped difference sign `sum[31]` works only when $a - b$ stays inside signed bounds $[-2^{31}, 2^{31} - 1]$.
Subtracting `INT32_MIN` ($-2^{31}$, `0x8000_0000`) minus `1` wraps around the 32-bit ring to $+2^{31} - 1$ (`0x7FFF_FFFF`), leaving `sum[31] = 0` and falsely claiming $-2^{31} \ge 1$.

Following Chapter 1's signed overflow analysis, define a 1-bit **signed overflow flag** $V$ equal to 1 whenever wrapping flips `sum[31]` opposite to the true sign of $a - b$, and 0 otherwise.
Checking all four combinations of operand sign bits `a[31]` and `b[31]` pins down $V$:

| `a[31]` (Sign of $a$) | `b[31]` (Sign of $b$) | True Range or Sign of $a - b$ | Can $a - b$ Overflow? | Overflow Condition $V$ |
| :---: | :---: | :--- | :---: | :--- |
| `0` ($a \ge 0$) | `0` ($b \ge 0$) | Fits in $[-(2^{31}-1), 2^{31}-1]$ | Never | `0` |
| `1` ($a < 0$) | `1` ($b < 0$) | Fits in $[-(2^{31}-1), 2^{31}-1]$ | Never | `0` |
| `0` ($a \ge 0$) | `1` ($b < 0$) | Strictly positive ($> 0$) | Yes, if wrapped `sum[31] == 1` | `1` when `sum[31] != a[31]` |
| `1` ($a < 0$) | `0` ($b \ge 0$) | Strictly negative ($< 0$) | Yes, if wrapped `sum[31] == 0` | `1` when `sum[31] != a[31]` |

Whenever `a` and `b` share a sign, $|a - b| \le 2^{31} - 1$ fits inside signed bounds, so $V = 0$ and `sum[31]` is exact.
Whenever their signs differ (`a[31] ^ b[31] == 1`), $1 \le |a - b| \le 2^{32} - 1$ wraps at most once past the sign boundary and flips `sum[31]` if and only if `sum[31] != a[31]`.
XORing `sum[31]` with $V$ cancels any overflow flip to produce `lt_signed`:

$$V = (a_{31} \oplus b_{31}) \cdot (\text{sum}_{31} \oplus a_{31}), \qquad \text{lt\_signed} = \text{sum}_{31} \oplus V$$

Testing `INT32_MIN - 1` (`0x8000_0000 - 1 = 0x7FFF_FFFF`) yields `a[31] = 1`, `b[31] = 0`, `sum[31] = 0`, so $V = 1$ and `lt_signed = 0 ^ 1 = 1`.
As a cross-check with Chapter 1's *Equality and Ordered Comparisons*, signed and unsigned ordering match when `a[31] == b[31]` and flip when top bits differ, so `lt_unsigned ^ a[31] ^ b[31]` agrees with `sum[31] ^ V` on all inputs.

<AluComparatorDiagram />

Selecting `0 vs INT32_MIN` in the flag extractor above demonstrates the positive wrap: $0 - (-2^{31})$ wraps to `0x8000_0000` (`sum[31] = 1`), yet $V = 1$ cancels it so `lt_signed = 0`.
Together, [`adder_subtractor`](../rtl/core/alu.sv#L63-L76) computes `sum`, `lt_signed`, and `lt_unsigned` in 14 lines of combinational logic:

<!-- book-sync: adder_subtractor -->
<<< @/systems/brain/rtl/core/alu.sv#L63-L76

## 4. Single-Cycle Logarithmic Barrel Shifter

RV32I executes three variable-distance bit shifts in one cycle: logical left (`SLL`), logical right (`SRL`), and arithmetic right (`SRA`), across distances 0..31.
Stepping one bit per clock wastes up to 31 cycles, whereas wiring direct 32-to-1 multiplexers per output bit needs $32 \times 31 = 992$ 2-to-1 switches per direction.

### Five-Stage Binary Multiplexer Cascade

Representing shift count `shamt = b[4:0]` in binary splits any shift $k \in [0, 31]$ into five power-of-two moves:

$$k = 16 \cdot \text{shamt}_4 + 8 \cdot \text{shamt}_3 + 4 \cdot \text{shamt}_2 + 2 \cdot \text{shamt}_1 + 1 \cdot \text{shamt}_0$$

Chaining five stages of 32 parallel 2-to-1 multiplexers—each stage shifting right by 1, 2, 4, 8, or 16 when its `shamt` bit is 1, or passing wires unchanged when 0—covers all 32 distances in $5 = \log_2 32$ stages.
Active right-shift stages inject a shared `fill_bit` into vacated upper lanes (`1'b0` for `SRL`, or `a[31]` for `SRA`).
Total switches drop from 992 down to $5 \times 32 = 160$ 2-to-1 multiplexers, while the critical path stays five switches deep.
Reading only `b[4:0]` enforces RV32I's modulo-32 shift mask automatically with zero extra masking hardware.

<BarrelShifterCascadeDiagram />

Toggling `shamt` bits in the five-stage cascade above highlights active power-of-two stages ($13 = 8 + 4 + 1$) while inactive stages pass the 32-bit bundle through untouched.

### Shared Shifter with Bit Reversal

A left shift is simply a right shift seen in a mirror.
On 8 bits, reversing `0000_0011` gives `1100_0000`, shifting right by 2 with zero fill gives `0011_0000`, and reversing back gives `0000_1100`, matching `0000_0011 << 2`.
Rather than duplicating a second 160-multiplexer cascade for left shifts, [`alu.sv`](../rtl/core/alu.sv) adds one direction control bit `is_left` (1 for `SLL`, and 0 otherwise).
When `is_left` equals 1, hardware reverses input wires (`shift_in[i] = a[31-i]`), runs the shared right-shift cascade with `fill_bit = 1'b0`, and reverses stage `s4` back (`shift_out[i] = s4[31-i]`).

For every lane satisfying $i + k \le 31$, that round-trip sends source bit $i$ to $(31 - i) - k$ and back to $31 - ((31 - i) - k) = i + k$.
Upper bits with $i + k \ge 32$ fall past index 31 while `fill_bit = 0` fills vacated low Bits $k-1..0$, matching a logical left shift.
In SystemVerilog, `{N{bit}}` replicates one bit across `N` wires, and a constant-bound `for` loop inside `always_comb` replicates wire multiplexers spatially at compile time rather than iterating over time.
Reusing one right-shift cascade cuts total shifter multiplexers from 320 down to 224 (160 shift switches plus 64 reversal switches), at the trade-off of two extra multiplexer levels on the shifter critical path (seven instead of five).

<BarrelShifterVisualizer />

Tracing the 8-lane default `SLL` mode in the schematic above shows outer reversal crossovers wrapping the `>>1`, `>>2`, and `>>4` stages while `fill_bit` feeds vacated lanes.

<!-- book-sync: barrel_shifter -->
<<< @/systems/brain/rtl/core/alu.sv#L92-L111

Each stage line inside [`barrel_shifter`](../rtl/core/alu.sv#L92-L111) builds one 32-bit multiplexer row.
For instance, `s1 = shamt[1] ? { {2{fill_bit}}, s0[31:2] } : s0;` keeps `s0` unchanged when `shamt[1] = 0`, or drops the low two bits and prepends two copies of `fill_bit` when `shamt[1] = 1`.
Both `for` loops select `a[31-i]` (or `s4[31-i]`) when `is_left` is 1 and pass bit `i` untouched otherwise.

## 5. Complete ALU Integration and Verification

Combining our 33-bit adder/subtractor, reversible 5-stage barrel shifter, and a 32-bit bitwise gate bank completes the combinational ALU.
Aligning its operation selector directly with RISC-V instruction bits keeps downstream decoding minimal while simulation proves lockstep equivalence with Chapter 1's Python oracle.

### Four-Bit Operation Encoding and Multiplexer

Our selector packs two instruction fields into four bits as `op[3:0] = {alt, funct3}`, pairing 3-bit `funct3` (Bits 14..12) with modifier bit `alt`.
On register-register `OP` instructions and immediate shifts (`SLLI`, `SRLI`, `SRAI`), `alt` comes directly from instruction Bit 30 (`funct7[5]`).
On the six non-shift immediate operations (`ADDI`, `SLTI`, `SLTIU`, `XORI`, `ORI`, `ANDI`), Bit 30 holds immediate data (`imm[10]`), so Chapter 4's decoder simply forces `alt = 0` instead of remapping opcodes.
Note that SystemVerilog writes sign-preserving arithmetic right shifts as `$signed(a) >>> b[4:0]` (whereas `barrel_shifter` realizes the exact same result using `fill_bit = a[31]`).

| 4-Bit `op` | Constant Name | Functional Block | Output Expression | Hardware Role |
| :---: | :--- | :--- | :--- | :--- |
| `4'b0000` | `ALU_ADD` | 33-bit Adder | `a + b` | Integer add, address base + offset |
| `4'b1000` | `ALU_SUB` | 33-bit Adder | `a + ~b + 1` | Integer subtraction |
| `4'b0001` | `ALU_SLL` | Barrel Shifter | `a << b[4:0]` | Logical left shift |
| `4'b0010` | `ALU_SLT` | 33-bit Adder | `{31'd0, sum[31] ^ V}` | Signed less-than (1 or 0) |
| `4'b0011` | `ALU_SLTU` | 33-bit Adder | `{31'd0, ~carry_out}` | Unsigned less-than (1 or 0) |
| `4'b0100` | `ALU_XOR` | Bitwise Bank | `a ^ b` | Bitwise exclusive-OR |
| `4'b0101` | `ALU_SRL` | Barrel Shifter | `a >> b[4:0]` | Logical right shift (zero-fill) |
| `4'b1101` | `ALU_SRA` | Barrel Shifter | `$signed(a) >>> b[4:0]` | Arithmetic right shift (sign-fill) |
| `4'b0110` | `ALU_OR` | Bitwise Bank | `a \| b` | Bitwise inclusive-OR |
| `4'b0111` | `ALU_AND` | Bitwise Bank | `a & b` | Bitwise AND bitmasking |
| Unused 6 codes | `default` | Result MUX | `32'd0` | Latch-free deterministic zero |

Continuous assignment `zero = (result == 32'd0)` builds a 32-input NOR reduction tree on the result output so downstream branch logic can test equality without a separate comparator.

<AluDatapathExplorer />

Stepping across operations in the datapath explorer above shows `op` driving internal flags (`is_sub`, `is_left`, `fill_bit`) while all three functional units feed the output multiplexer in parallel.

<!-- book-sync: result_mux -->
<<< @/systems/brain/rtl/core/alu.sv#L116-L131

Pre-assigning `result = 32'd0` ahead of `case (op)` inside [`result_mux`](../rtl/core/alu.sv#L116-L131) guarantees zero inferred latches across all 16 patterns, including the six reserved codes.

### Verilator Simulation and Oracle Lockstep

To verify [`alu.sv`](../rtl/core/alu.sv) without manual guesswork, [`Makefile`](../tb/Makefile) compiles our SystemVerilog via **Verilator** (`-Wall`) into native C++ driven by Python async coroutines under **Cocotb**.
Each test drives `op`, `a`, and `b`, advances simulated time by 1 ns so Verilator re-evaluates all combinational wires, and checks `result` and `zero` against two references: pure math (`expected_alu`) and real execution inside Chapter 1's [`Oracle`](../sim/oracle.py#L835-L1347).
Because Verilator models zero gate delay, these checks prove logical equivalence, while physical propagation delay is verified separately by static timing analysis after placement and routing.

<!-- book-sync: oracle_alu_eval -->
<<< @/systems/brain/tb/test_alu.py#L198-L214

Inside [`oracle_alu_eval`](../tb/test_alu.py#L198-L214), each check loads `a` and `b` into registers `TEST_RS1` and `TEST_RS2`, packs an authentic `OPCODE_OP` instruction word, and runs [`Oracle.step()`](../sim/oracle.py#L1289-L1329) to confirm bit-exact wire equality.

Six Cocotb suites in [`test_alu.py`](../tb/test_alu.py) target distinct hardware failure modes:
1. **Carry and Overflow Boundaries**: Full 32-bit ripple (`0xFFFF_FFFF + 1`), borrow (`0 - 1`), and signed overflow (`INT32_MAX + 1`, `INT32_MIN - 1`).
2. **Signed and Unsigned Comparisons**: All 81 pairs across nine boundary values proving `SLT` and `SLTU` match Python and `Oracle`.
3. **Exhaustive Barrel Shifter**: Every distance 0..31 across seven bit patterns plus dirty upper bits (`0xDEAD_BEE0`) proving `b[4:0]` masking.
4. **Bitwise Column Coverage**: Truth-table nibbles (`0x5555_5555` vs `0x3333_3333`) and self-canceling `XOR` asserting `zero = 1`.
5. **Reserved Opcode Latch Guard**: Driving a non-zero `ALU_ADD` output right before every unused 4-bit opcode to catch stale latch retention.
6. **Seeded Randomized Lockstep**: One thousand random `(op, a, b)` vectors plus 250 full `Oracle.step()` instruction comparisons.

Running `make -C systems/brain/tb MODULE=test_alu` passes all 6/6 Cocotb suites cleanly in 0.12 s with zero Verilator warnings.
Synthesizing [`alu.sv`](../rtl/core/alu.sv) with Yosys (`synth_gowin -top alu`) maps [`adder_subtractor`](../rtl/core/alu.sv#L63-L76) onto 33 Gowin carry slices, compiles [`barrel_shifter`](../rtl/core/alu.sv#L92-L111) and [`result_mux`](../rtl/core/alu.sv#L116-L131) onto LUT4 and local MUX tiles, and confirms zero inferred latches or clocked registers.

::: info Upcoming in Step brain-03
This chapter continues in `brain-03` (Sequential Logic) with clocked flip-flops, clock-period timing windows, a 32x32 register file, and constant sign extension.
:::
