# Chapter 2 Combinational and Sequential Logic

Chapter 1 defined the **Instruction Set Architecture**, or ISA, as an instruction-by-instruction software contract implemented in [`oracle.py`](../sim/oracle.py).
Turning that sequential Python specification into physical silicon starts by building circuits whose output voltages depend solely on their present input voltages, with zero stored history.
The first half of this chapter constructs the 32-bit combinational **Arithmetic Logic Unit**, or ALU, in [`alu.sv`](../rtl/core/alu.sv) together with its automated verification suite in [`test_alu.py`](../tb/test_alu.py).

## 1. Stateless Combinational Circuits

Every physical logic signal inside the `brain` processor travels along microscopic copper tracks carrying either a low voltage (0 V) representing binary 0 or a high supply voltage ($V_{\text{DD}}$) representing binary 1.
Because no circuit can charge wire voltages instantaneously, hardware separates stateless gate networks that continuously recompute values from clocked memory elements that capture results at discrete ticks.

### Transistors, RC Delay, and CMOS Gates

A **combinational circuit** connects voltage-controlled switches whose steady output depends strictly on the current voltages at its inputs, never on past inputs.
Inside modern digital chips, each physical switch is a **Metal-Oxide-Semiconductor Field-Effect Transistor** (**MOSFET**) arranged in complementary pull-up and pull-down pairs (**Complementary Metal-Oxide-Semiconductor**, or CMOS).
In that pair, an **nMOS** transistor connects an output wire downward to ground (`GND`, 0) when its input is HIGH (1), whereas a **pMOS** transistor connects upward to supply $V_{\text{DD}}$ (1) when its input is LOW (0).

Every conducting transistor channel resists current flow (**resistance**, $R$), while every transistor output terminal (**drain**, capacitance $C_d$) plus copper wire attached to the output node stores electric charge (**capacitance**, $C$).
When transistors wire in **series**, current flows through each channel one after another so their resistances add ($R_{\text{total}} = R_1 + R_2 + \dots + R_k$); when transistor drains share one output wire in **parallel**, all charge buckets charge to the same node voltage simultaneously so their capacitances add ($C_{\text{total}} = C_1 + C_2 + \dots + C_k$).
Charging or discharging that node capacitance takes time proportional to $R_{\text{total}} \times C_{\text{total}}$ under a single-edge lumped model (dominated by the output wire and drains when one stacked branch switches while parallel branches remain off).

Wiring pMOS pull-ups above the output wire and complementary nMOS pull-downs below builds three physical **inverting primitive** gates directly:
- **NOT Gate (Inverter, 2 Transistors)**: One pMOS pulls the output HIGH when input `a = 0`, and one nMOS pulls LOW when `a = 1`, flipping `0 <-> 1`.
- **NAND Gate (4 Transistors)**: Two parallel pMOS transistors pull HIGH if either input is 0, while two series nMOS transistors pull LOW only when both inputs equal 1 (`~(a & b)`).
- **NOR Gate (4 Transistors)**: Two series pMOS transistors pull HIGH only when both inputs equal 0, while two parallel nMOS transistors pull LOW if either input equals 1 (`~(a | b)`).

Extending a single NAND or NOR gate to $k$ inputs (**fan-in** $k$) stacks $k$ series transistors on one side ($R_{\text{total}} = k R$) while hanging $k + 1$ transistor drains on the output node ($C_{\text{total}} = (k + 1) C_d$, counting all $k$ parallel transistors plus the single output-side transistor of the series stack).
Under that scaling, doubling fan-in from $k = 2$ to $k = 4$ doubles path resistance ($2R \to 4R$) while raising output drain capacitance from $3 C_d$ to $5 C_d$, multiplying worst-case $R_{\text{total}} \times C_{\text{total}}$ switching delay from $6 R C_d$ to $20 R C_d$ ($3.33\times$, more than three times) unless large gates are factored into shallow trees.

Because single CMOS stages naturally invert inputs, non-inverting gates and compound selectors are **composite circuits** built by combining primitives:

| Gate | Construction and Behavior | CMOS Transistors |
| :--- | :--- | :---: |
| **AND** | Four-transistor NAND stage followed by an inverter (1 when `a = 1` and `b = 1`) | 6 |
| **OR** | Four-transistor NOR stage followed by an inverter (1 when `a = 1` or `b = 1`) | 6 |
| **Exclusive-OR** (**XOR**) | Cross-coupled switches (1 when `a != b`) | 12 |
| **2-to-1 Multiplexer** (**MUX**) | Pass-transistor switch cell outputting `a` when `sel = 0` or `b` when `sel = 1` | 12 (20 as discrete gates) |

<CmosGateVisualizer />

Clicking `NOT`, `NAND`, `NOR`, and `AND` in the CMOS visualizer above illustrates why NAND and NOR execute in one inverting transistor stage while non-inverting AND must pay the combined RC switching delay of two sequential stages.
Chaining logic stages from primary inputs to output `y` creates competing signal paths whose slowest end-to-end sequence sets overall **propagation delay** ($t_{\text{pd}}$) along the **critical path**.

```mermaid
flowchart TD
    A["Input Wire a"] --> AND1["AND Gate (~sel & a)"]
    SEL["Select Wire sel"] --> INV["Inverter (~sel)"]
    INV --> AND1
    SEL --> AND2["AND Gate (sel & b)"]
    B["Input Wire b"] --> AND2
    AND1 --> OR1["OR Gate Combines Paths"]
    AND2 --> OR1
    OR1 -->|"Slowest Chain Sets t_pd"| OUT["Output Wire y"]
```

As shown in the four-gate 2-to-1 MUX schematic above (inverter, two AND gates, and an OR gate totaling $2 + 6 + 6 + 6 = 20$ transistors rather than a compact 12-transistor pass-transistor cell), the upper select path from `sel` through the inverter (`~sel`), upper AND gate, and final OR gate traverses three gate stages while the lower `sel & b` path traverses two, making that three-stage upper branch the critical path that sets $t_{\text{pd}}$.

### Mapping Logic onto FPGA Look-Up Tables

Rather than fabricating custom transistor masks for every gate, our Gowin GW2A target **Field-Programmable Gate Array**, or FPGA, implements combinational logic inside a grid of uniform **4-input Look-Up Tables** (**LUT4s**).
Each LUT4 stores all 16 rows of an arbitrary 4-input truth table inside 16 microscopic Static Random-Access Memory (**SRAM**) configuration bits and uses the four input wires `I3..I0` to drive an internal 16-to-1 multiplexer selecting output bit `F` in one fixed lookup pass.

When a combinational equation uses five to eight inputs, neighboring LUT4 tiles pair through dedicated local multiplexers (`MUX2_LUT5` through `MUX2_LUT8`) inside the same logic tile before ever touching slower chip-wide routing wires.
On FPGA silicon, therefore, a 24-transistor 3-input odd-parity XOR (two cascaded 12-transistor XOR gates) or 12-transistor 2-to-1 MUX consumes the exact same single LUT4 tile and lookup latency as a 6-transistor AND gate because every $\le 4$-input truth table compiles to one 16-bit SRAM table.

<FpgaLutVisualizer />

Switching between `2-Input AND`, `2-Input XOR`, `2-to-1 MUX`, and `3-Input Odd Parity` in the LUT4 schematic above demonstrates how four distinct CMOS transistor counts map uniformly onto one identically sized 16-to-1 SRAM lookup tile.

### Combinational Logic in SystemVerilog

SystemVerilog describes combinational gate and wire networks using the 4-state `logic` signal type, which models low `0`, high `1`, unknown `X`, and undriven `Z`, with wide vectors ordered from most significant index to least significant index as `logic [31:0]` for Bits 31..0.
Multi-bit constants specify width, base, and value explicitly (such as `1'b0` for a 1-bit binary zero or `32'd0` for a 32-bit decimal zero), braces concatenate signals (`{hi, lo}`), and nested braces replicate a bit across `N` wires (`{N{bit}}`).
Hardware multiplexing inline uses the ternary operator (`cond ? b : a` matching a 2-to-1 MUX), direct wire equations use a **continuous assignment** (`assign`), and multi-branch conditional hardware uses an `always_comb` procedural block with immediate `=` assignments so synthesis compilers build pure combinational logic.
Constant-bound `for` loops written inside `always_comb` replicate wires and gates spatially across bit lanes at compile time rather than iterating sequentially.

Leaving an output wire unassigned along any conditional path inside an `always_comb` block creates a synthesis hazard called an **inferred latch**.
Because hardware cannot leave a driven wire undefined when an unhandled branch is active, the compiler inserts a **level-sensitive** storage element that passes inputs continuously while enabled and freezes its last output whenever the enable turns off, leaking stale state across operations.
Assigning an explicit default value at the top of every `always_comb` block and closing every `case` statement with a `default:` branch eliminates latch inference completely.

[`alu.sv`](../rtl/core/alu.sv) exposes five ports matching the 32-bit Base Integer (**RV32I**) datapath: two 32-bit operands `a` and `b`, a 4-bit operation selector `op` (selecting among the ten RV32I operations tabulated in Section 5.1), a 32-bit `result`, and a 1-bit `zero` flag indicating whether `result` equals zero so downstream branch comparisons avoid adding a separate equality comparator.

<!-- book-sync: alu["module alu".."ALU module port list"] -->
<<< @/systems/brain/rtl/core/alu.sv#L30-L36

Grouping those inputs and outputs inside one stateless module establishes an unambiguous hardware contract before any arithmetic block is implemented.
Every internal signal computed from `a`, `b`, and `op` settles in a single combinational pass without clocks or reset pins.

## 2. Binary Adders and Carry Propagation

Addition sits at the heart of every processor instruction, driving address offsets, loop increments, subtraction, and ordered comparisons.
Understanding how binary addition maps onto gates reveals why naive chaining slows down wide registers and how both parallel lookahead trees and dedicated FPGA carry hardware break that bottleneck.

### Half Adders and Full Adders

To keep boolean gate algebra distinct from integer addition $+$, we write $\cdot$ for AND, $\lor$ for OR, and $\oplus$ for XOR throughout this chapter.
Adding two single-bit wires $a_0$ and $b_0$ produces a 2-bit integer sum spanning 0, 1, or 2 (`0b00`, `0b01`, `0b10`), which a **half adder** computes as kept sum bit $s_0 = a_0 \oplus b_0$ and outgoing carry $c_1 = a_0 \cdot b_0$.
Because bit positions above column 0 also receive an incoming carry bit $c_{\text{in}}$ from their right-hand neighbor, multi-bit adders replace half adders with a 3-input **full adder** summing integer bits $a_i + b_i + c_{\text{in}} \in \{0, 1, 2, 3\}$.

| $a_i$ | $b_i$ | $c_{\text{in}}$ | Exact Sum | Kept Bit $s_i$ | Carry Out $c_{\text{out}}$ |
| :---: | :---: | :---: | :---: | :---: | :---: |
| `0` | `0` | `0` | $0$ | `0` | `0` |
| `0` | `0` | `1` | $1$ | `1` | `0` |
| `0` | `1` | `0` | $1$ | `1` | `0` |
| `0` | `1` | `1` | $2$ | `0` | `1` |
| `1` | `0` | `0` | $1$ | `1` | `0` |
| `1` | `0` | `1` | $2$ | `0` | `1` |
| `1` | `1` | `0` | $2$ | `0` | `1` |
| `1` | `1` | `1` | $3$ | `1` | `1` |

The sum bit $s_i$ matches the odd-parity XOR of all three inputs, while $c_{\text{out}}$ asserts whenever at least two inputs equal 1—meaning either both $a_i$ and $b_i$ equal 1, or exactly one of them equals 1 ($a_i \oplus b_i = 1$) alongside $c_{\text{in}} = 1$.

$$s_i = a_i \oplus b_i \oplus c_{\text{in}}, \qquad c_{\text{out}} = (a_i \cdot b_i) \lor (c_{\text{in}} \cdot (a_i \oplus b_i))$$

Substituting $a_i = 1$, $b_i = 1$, and $c_{\text{in}} = 1$ yields $s_i = 1 \oplus 1 \oplus 1 = 1$ and $c_{\text{out}} = (1 \cdot 1) \lor (1 \cdot 0) = 1$, matching $1 + 1 + 1 = 3 = 2 \times 1 + 1$.

### Ripple-Carry Delay Scaling

Connecting $N$ full adders side by side by wiring $c_{\text{out}}$ of Bit $i$ into $c_{\text{in}}$ of Bit $i+1$ builds an $N$-bit **ripple-carry adder**.
Although this layout uses minimal hardware area, every upper bit must wait for its right-hand neighbor's carry wire to stabilize before computing its own valid sum and carry.

Testing the boundary sum `0xFFFF_FFFF + 1` illustrates the worst-case critical path across all 32 columns.
In that sum, column 0 holds $a_0 = 1$ and $b_0 = 1$ so $1 + 1 = 2$ emits an outgoing carry 1, while every higher column from 1 through 31 holds $a_i = 1$ and $b_i = 0$.
That single incoming carry ripples through every stage from column 1 all the way up to column 31, flipping every sum bit from 1 to 0 and raising the final outgoing carry $c_{32} = 1$.
If one full adder introduces delay $t_{\text{FA}}$, worst-case ripple-carry latency grows linearly as $t_{\text{ripple}} \approx N \, t_{\text{FA}}$ ($O(N)$), throttling clock frequency as word width grows.

<RippleCarryVisualizer />

Toggling inputs or clicking `Worst-Case Ripple (15 + 1)` versus `No Ripple (5 + 2)` in the 4-bit ripple chain above traces how active carry signals cascade sequentially right-to-left while independent columns settle in $1 \times t_{\text{FA}}$.

### Carry Generate and Propagate Lookahead

Eliminating that linear carry wait asks a simple local question at every bit column before any incoming carry $c_i$ arrives: can Bit $i$ predict what it does to a carry purely from $a_i$ and $b_i$?
Each column behaves in one of two active roles:
- **Carry Generate ($G_i = a_i \cdot b_i$)**: When both $a_i = 1$ and $b_i = 1$, column $i$ unconditionally produces outgoing carry $c_{i+1} = 1$ regardless of incoming carry $c_i$.
- **Carry Propagate ($P_i = a_i \oplus b_i$)**: When exactly one of $a_i$ or $b_i$ equals 1, column $i$ forwards incoming carry $c_i$ untouched to $c_{i+1}$ (and when both inputs equal 0, $G_i = P_i = 0$ kills any incoming carry).

Writing the outgoing carry $c_{i+1}$ of column $i$ in terms of those two precomputed flags gives the boolean recurrence $c_{i+1} = G_i \lor (P_i \cdot c_i)$.
Unrolling that recurrence from $c_0$ across a 4-bit group replaces serial ripple wires with direct parallel logic driven strictly by $c_0$ and the local $G_i, P_i$ signals.

For Bit 0, $c_1 = G_0 \lor (P_0 \cdot c_0)$ settles directly from primary inputs.
Substituting $c_1$ into $c_2 = G_1 \lor (P_1 \cdot c_1)$ expands the next stage into one two-level sum of products.

$$c_2 = G_1 \lor (P_1 \cdot G_0) \lor (P_1 \cdot P_0 \cdot c_0)$$

Repeating that substitution through Bit 2 and Bit 3 produces $c_3$ and group carry-out $c_4$ simultaneously in constant gate depth without waiting for intermediate carries to ripple.

$$c_3 = G_2 \lor (P_2 \cdot G_1) \lor (P_2 \cdot P_1 \cdot G_0) \lor (P_2 \cdot P_1 \cdot P_0 \cdot c_0)$$

$$c_4 = G_3 \lor (P_3 \cdot G_2) \lor (P_3 \cdot P_2 \cdot G_1) \lor (P_3 \cdot P_2 \cdot P_1 \cdot G_0) \lor (P_3 \cdot P_2 \cdot P_1 \cdot P_0 \cdot c_0)$$

Remembering Section 1.1's RC fan-in law explains why flat unrolling cannot continue straight to 32 bits: a flat 33-input gate stacks 33 series transistors ($33 R$) while loading the output with 34 parallel drains ($34 C_d$), stalling switching far worse than a ripple chain.
Instead, wide adders keep fan-in capped at 5 inputs by organizing 4-bit blocks into a **hierarchical carry-lookahead adder tree**: Block 0 (Bits 3..0) exports one **group propagate** flag ($P^*_0 = P^*_{[3:0]}$) signaling that every column in the group propagates.

$$P^*_0 = P^*_{[3:0]} = P_3 \cdot P_2 \cdot P_1 \cdot P_0$$

Block 0 simultaneously exports one **group generate** flag ($G^*_0 = G^*_{[3:0]}$) signaling that the 4-bit slice creates a carry internally.

$$G^*_0 = G^*_{[3:0]} = G_3 \lor (P_3 \cdot G_2) \lor (P_3 \cdot P_2 \cdot G_1) \lor (P_3 \cdot P_2 \cdot P_1 \cdot G_0)$$

In a 16-bit two-level tree, four 4-bit leaf blocks (`k = 0..3`) feed their $(G^*_k, P^*_k)$ pairs upward into one second-level lookahead block using the exact same recurrence to emit block carries $c_4, c_8, c_{12}, c_{16}$ in parallel and feed them back down.

$$c_4 = G^*_0 \lor (P^*_0 \cdot c_0), \qquad c_8 = G^*_1 \lor (P^*_1 \cdot G^*_0) \lor (P^*_1 \cdot P^*_0 \cdot c_0)$$

Scaling to 32 bits repeats the same 4-way grouping one more level: eight 4-bit blocks feed two 16-bit Level-2 groups whose summaries feed a single Level-3 root, achieving $\lceil \log_4 32 \rceil = 3$ bounded-fan-in levels ($O(\log N)$).

<CarryLookaheadTreeVisualizer />

Testing `Full Tree Carry (0xFFFF + 1)` in the 16-bit hierarchical tree above shows Block 0 (`0xF + 0x1`) exporting $G^*_0 = 1$ ($P^*_0 = 0$) while Blocks 1 through 3 simultaneously export $P^* = 1$.
Receiving those four pairs at once lets the Level-2 unit assert $c_4 = c_8 = c_{12} = c_{16} = 1$ in a single parallel pass before each block resolves its internal bit carries.

### Dedicated Carry Chains on FPGA Fabric

While a hierarchical lookahead tree achieves $O(\log N)$ delay on custom silicon chips with dedicated wires, implementing multi-level tree wiring over an FPGA's programmable switch-matrix routing grid forces signals to hop through slow inter-tile switches that negate the lookahead speedup.
To keep FPGA addition fast without spending extra LUT4 tiles on tree routing, Gowin GW2A silicon hardwires a dedicated high-speed copper carry spine directly between adjacent logic slices, turning each slice into a 1-bit **Gowin carry slice** (labeled an ALU cell in vendor documentation, distinct from our processor ALU).

Inside each Gowin carry slice, programmable lookup logic evaluates the local propagate bit $P_i = a_i \oplus b_i$ and generate bit $G_i = a_i \cdot b_i$.
A dedicated hardwired carry multiplexer (`COUT = P_i ? CIN : G_i`) sends `COUT` straight along the adjacent copper spine into `CIN` of Bit $i+1$, bypassing general switch-matrix routing completely while a local XOR gate computes `sum[i] = P_i ^ CIN`.
Our open-source hardware compiler **Yosys** detects 32-bit binary addition patterns (`a + b`) automatically and chains 32 hardwired carry slices together at speeds beating LUT lookahead trees.

<FpgaCarryChainVisualizer />

Toggling `CIN[0]` and individual bits of `a` and `b` in the FPGA fabric diagram above contrasts slow general LUT4 switch-matrix hops against direct `COUT -> CIN` carry propagation along the dedicated copper spine.

## 3. Unified Subtraction and Comparisons

Supporting `SUB`, signed `SLT`, and unsigned `SLTU` does not require building separate subtraction or magnitude-comparator blocks alongside the adder.
Extending the 32-bit adder by one carry-in bit and one extra output bit lets a single hardware unit perform addition, subtraction, and both RISC-V comparison semantics simultaneously.

### Shared Adder and Subtractor Datapath

Chapter 1 proved that negating a 32-bit two's-complement integer equals inverting every bit and adding one: $-b \equiv \bar{b} + 1 \pmod{2^{32}}$.
Because subtracting $b$ means adding $-b$, hardware toggles a single control bit `is_sub` to invert all 32 bits of `b` (`b_eff = is_sub ? ~b : b`) and injects `is_sub` directly into Bit 0's carry-in.

Extending both operands to 33 bits (`{1'b0, a}` and `{1'b0, b_eff}`) prevents Bit 31's carry-out from dropping off the end of the word, capturing it in Bit 32 via `{carry_out, sum} = {1'b0, a} + {1'b0, b_eff} + {32'd0, is_sub}`.
When `op` selects addition (`ALU_ADD`, defined alongside the other operation constants in Section 5.1), `is_sub` equals 0, so the unit evaluates `a + b + 0` and writes the lower 32 bits into `sum`.
When `op` selects subtraction or comparison (`ALU_SUB`, `ALU_SLT`, or `ALU_SLTU`), `is_sub` equals 1, feeding `a + ~b + 1` through the exact same hardwired Gowin carry chain (plus one extra slice capturing Bit 32).

<AdderSubtractorMuxDiagram />

Switching `is_sub` between `0` (`ALU_ADD`) and `1` (`SUB / SLT / SLTU`) in the datapath schematic above shows one control wire steering both the 2-to-1 `~b` inversion multiplexer and the Bit-0 `c_in` wire simultaneously.

### Unsigned Comparison from Carry Out

Examining the exact 33-bit integer sum before any 32-bit truncation explains why inverted carry-out computes unsigned less-than (`a < b`) with zero extra gates.
For any two unsigned 32-bit integers $a, b \in [0, 2^{32} - 1]$, bitwise inversion satisfies $\bar{b} = (2^{32} - 1) - b$ because every bit position contributes $1 - b_i$.

Substituting $\bar{b}$ into the 33-bit hardware sum gives an exact algebraic identity over ordinary integers:

$$S_{33} = a + \bar{b} + 1 = a + (2^{32} - 1 - b) + 1 = 2^{32} + (a - b)$$

Because $a - b$ lies within $[-(2^{32} - 1), +(2^{32} - 1)]$, the exact sum $S_{33}$ lies strictly within $[1, 2^{33} - 1]$ and splits cleanly across threshold $2^{32}$:
- **No Borrow ($a \ge b$)**: Since $a - b \ge 0$, we have $S_{33} = 2^{32} + (a - b) \ge 2^{32}$, forcing Bit 32 (`carry_out`) equal to 1 and `lt_unsigned = ~carry_out = 0`.
- **Borrow Required ($a < b$)**: Since $a - b < 0$, we have $S_{33} = 2^{32} + (a - b) < 2^{32}$, leaving Bit 32 (`carry_out`) equal to 0 and `lt_unsigned = ~carry_out = 1`.

Testing `a = 0` and `b = 1` confirms this rule concretely: $\bar{1} = 2^{32} - 2$ (`0xFFFF_FFFE`), so $S_{33} = 0 + (2^{32} - 2) + 1 = 2^{32} - 1$, giving `carry_out = 0` and `lt_unsigned = 1`.
Testing equal operands `a = 5` and `b = 5` gives $S_{33} = 5 + (2^{32} - 6) + 1 = 2^{32}$, setting `carry_out = 1` and `lt_unsigned = 0`.

### Signed Comparison and Overflow Correction

Checking only the result sign bit `sum[31]` of `a - b` works whenever the true signed difference fits inside $[-2^{31}, 2^{31} - 1]$, yet fails catastrophically whenever subtraction overflows 32-bit two's complement.
Take `a = INT32_MIN` (-2,147,483,648, `0x8000_0000`) and `b = 1`: true difference -2,147,483,649 wraps around the modular ring to +2,147,483,647 (`0x7FFF_FFFF`), leaving `sum[31] = 0` and falsely claiming $-2{,}147{,}483{,}648 \ge 1$.

Tracing all four possible combinations of the operand sign bits `a[31]` and `b[31]` reveals exactly when wrapped subtraction flips sign illegally:

| `a[31]` (Sign of $a$) | `b[31]` (Sign of $b$) | True Range or Sign of $a - b$ | Can $a - b$ Overflow? | Overflow Condition $V$ |
| :---: | :---: | :--- | :---: | :--- |
| `0` ($a \ge 0$) | `0` ($b \ge 0$) | Fits in $[-(2^{31}-1), 2^{31}-1]$ | Never | `0` |
| `1` ($a < 0$) | `1` ($b < 0$) | Fits in $[-(2^{31}-1), 2^{31}-1]$ | Never | `0` |
| `0` ($a \ge 0$) | `1` ($b < 0$) | Strictly positive ($> 0$) | Yes, if wrapped `sum[31] == 1` | `1` when `sum[31] != a[31]` |
| `1` ($a < 0$) | `0` ($b \ge 0$) | Strictly negative ($< 0$) | Yes, if wrapped `sum[31] == 0` | `1` when `sum[31] != a[31]` |

Whenever `a` and `b` share the same sign, subtracting two numbers of equal sign keeps $|a - b| \le 2^{31} - 1$ inside signed bounds, so $V = 0$ and `sum[31]` is always exact.
Whenever `a` and `b` carry opposite signs (`a[31] ^ b[31] == 1`), the true mathematical difference must retain the sign of `a` while satisfying $1 \le |a - b| \le 2^{32} - 1 < 2^{32}$, so overflow can wrap past the sign boundary at most once and flips `sum[31]` if and only if overflow occurred ($V = 1$).
Combining `sum[31]` with overflow indicator $V$ produces the exact signed comparison output `lt_signed`:

$$V = (a_{31} \oplus b_{31}) \cdot (\text{sum}_{31} \oplus a_{31}), \qquad \text{lt\_signed} = \text{sum}_{31} \oplus V$$

When no overflow occurs ($V = 0$), `sum[31] ^ 0` keeps the raw sign bit; when overflow wraps the sign bit ($V = 1$), XORing with 1 flips `sum[31]` back to the true mathematical inequality sign.
Checking our earlier trap `INT32_MIN - 1` (`0x8000_0000 - 1 = 0x7FFF_FFFF`) yields `a[31] = 1`, `b[31] = 0`, `sum[31] = 0`, giving $V = (1 \oplus 0) \cdot (0 \oplus 1) = 1$ and `lt_signed = 0 ^ 1 = 1` (`INT32_MIN < 1` holds).

<AluComparatorDiagram />

Selecting `0 vs INT32_MIN` in the interactive comparison extractor above demonstrates the symmetric positive-overflow trap: $0 - (-2^{31}) = +2^{31}$ wraps past `INT32_MAX` into `0x8000_0000` (`sum[31] = 1`), yet $V = 1$ cancels `sum[31]` cleanly so `lt_signed = 1 ^ 1 = 0`.
With all three outputs (`sum`, `lt_signed`, and `lt_unsigned`) derived, [`adder_subtractor`](../rtl/core/alu.sv#L63-L76) implements the entire arithmetic and comparison core inside 14 lines of combinational logic.

<!-- book-sync: adder_subtractor -->
<<< @/systems/brain/rtl/core/alu.sv#L63-L76

## 4. Single-Cycle Logarithmic Barrel Shifter

Besides addition and comparisons, RV32I executes three variable-distance bit shifts in one cycle: logical left (`SLL`), logical right (`SRL`), and arithmetic right (`SRA`), across any shift count 0..31.
Repeating 1-bit shifts sequentially takes up to 31 steps, while wiring every output bit directly to a 32-to-1 multiplexer requires $31$ 2-to-1 switches per output lane ($32 \times 31 = 992$ multiplexers per direction, or nearly 3,000 if built separately).

### Five-Stage Binary Multiplexer Cascade

Representing the 5-bit shift count `shamt = b[4:0]` in binary decomposes any distance $k \in [0, 31]$ into five independent power-of-two moves:

$$k = 16 \cdot \text{shamt}_4 + 8 \cdot \text{shamt}_3 + 4 \cdot \text{shamt}_2 + 2 \cdot \text{shamt}_1 + 1 \cdot \text{shamt}_0$$

Wiring five stages of 32 2-to-1 multiplexers in series—shifting right by 1, 2, 4, 8, or 16 bits when the corresponding `shamt` bit is 1, or passing wires unchanged when 0—implements all 32 possible shift distances in $5 = \log_2 32$ multiplexer stages.
Total multiplexer count drops from 992 down to $5 \times 32 = 160$ 2-to-1 multiplexers, matching the critical-path depth of just five 2-to-1 switches.
Reading only `b[4:0]` automatically ignores upper bits `b[31:5]`, enforcing RV32I's modulo-32 shift-count mask with zero extra comparison logic.

<BarrelShifterCascadeDiagram />

Toggling individual bits of `shamt[4:0]` in the five-stage cascade schematic above highlights which power-of-two shift layers activate (`13 = 8 + 4 + 1`) while inactive layers pass the 32-bit bundle straight through.

### Shared Shifter with Bit Reversal

Instead of duplicating a 160-multiplexer cascade for left shifts alongside right shifts, [`alu.sv`](../rtl/core/alu.sv) exploits symmetry: reversing input bits (`shift_in[i] = a[31-i]`), shifting right by $k$ through intermediate stages `s0` through `s4`, and reversing `s4` back (`shift_out[i] = s4[31-i]`) maps every source bit $i$ with $i + k \le 31$ to $(31 - i) - k$ and back to $31 - ((31 - i) - k) = i + k$, while bits with $i + k \ge 32$ shift out and `fill_bit = 0` fills vacated low lanes `k-1..0`, yielding an exact left shift by $k$.
As noted in Section 1.3, each constant-bound `for` loop inside `always_comb` expands statically during synthesis into 32 parallel 2-to-1 multiplexers (one reversal layer on the input and one on the output), cutting total shifter multiplexers from 320 (two separate 5-stage cascades) down to 224 (160 shift-stage multiplexers plus 64 reversal multiplexers).

Selecting `fill_bit = (op == ALU_SRA) ? a[31] : 1'b0` injects 0 into vacated upper lanes during both logical right (`SRL`) and reversed left (`SLL`) shifts, while replicating sign bit `a[31]` during arithmetic right shifts (`SRA`).

<BarrelShifterVisualizer />

Tracing the 8-lane bit-wire schematic above shows how activating `SLL` crosses the outer reversal wires (`[i] <-> [7-i]`) around the same `>>1`, `>>2`, and `>>4` shift stages and injects `fill_bit` along the top rail into vacated lanes.

<!-- book-sync: barrel_shifter -->
<<< @/systems/brain/rtl/core/alu.sv#L92-L111

Inspecting [`barrel_shifter`](../rtl/core/alu.sv#L92-L111) confirms that `shift_in` and intermediate stages `s0` through `s4` maintain exact 32-bit concatenation widths across every shift stage, keeping strict hardware lint checks clean.

## 5. Complete ALU Integration and Verification

Combining the shared 33-bit adder/subtractor, the reversible 5-stage barrel shifter, and a 32-bit bitwise gate bank completes our stateless execution core.
Mapping its selector directly onto RISC-V instruction bits keeps downstream decoding minimal while exhaustive simulation proves hardware equivalence against Chapter 1's Python model.

### Four-Bit Operation Encoding and Multiplexer

Our ALU selector packs two signals into 4 bits as `op[3:0] = {alt, funct3}`, pairing the 3-bit sub-operation code `funct3` (Bits 14..12) with one modifier bit `alt`.
On all ten register-register `OP` instructions and all three immediate shift instructions (`SLLI`, `SRLI`, `SRAI`), `alt` comes straight from instruction Bit 30 (`funct7[5]`); on the remaining six non-shift immediate instructions (`ADDI`, `SLTI`, `SLTIU`, `XORI`, `ORI`, `ANDI`), Bit 30 carries immediate data (`imm[10]`) instead of `funct7`, so the upcoming Chapter 4 decoder simply forces `alt = 0` rather than building a full opcode-remapping table.

| 4-Bit `op` | Constant Name | Functional Block | Output Expression | Hardware Role |
| :---: | :--- | :--- | :--- | :--- |
| `4'b0000` | `ALU_ADD` | 33-bit Adder | `a + b` | Integer add, address base + offset |
| `4'b1000` | `ALU_SUB` | 33-bit Adder | `a + ~b + 1` | Integer subtraction |
| `4'b0001` | `ALU_SLL` | Barrel Shifter | `a << b[4:0]` | Logical left shift |
| `4'b0010` | `ALU_SLT` | 33-bit Adder | `{31'd0, sum[31] ^ V}` | Signed less-than (1 or 0) |
| `4'b0011` | `ALU_SLTU` | 33-bit Adder | `{31'd0, ~carry_out}` | Unsigned less-than (1 or 0) |
| `4'b0100` | `ALU_XOR` | Bitwise Bank | `a ^ b` | Bitwise exclusive-OR |
| `4'b0101` | `ALU_SRL` | Barrel Shifter | `a >> b[4:0]` | Logical right shift (zero-fill) |
| `4'b1101` | `ALU_SRA` | Barrel Shifter | `fill_bit = a[31]` right shift | Arithmetic right shift (sign-fill) |
| `4'b0110` | `ALU_OR` | Bitwise Bank | `a \| b` | Bitwise inclusive-OR |
| `4'b0111` | `ALU_AND` | Bitwise Bank | `a & b` | Bitwise AND bitmasking |
| Unused 6 codes | `default` | Result MUX | `32'd0` | Latch-free deterministic zero |

Continuous assignment `zero = (result == 32'd0)` synthesizes a 32-input NOR reduction tree on the result multiplexer output so branch comparisons can check equality cleanly on `SUB` or `XOR` results.

<AluDatapathExplorer />

Stepping through operations in the interactive datapath explorer above shows `op` steering unit control flags (`is_sub`, `is_left`, `fill_bit`) while all three functional blocks compute in parallel ahead of the output multiplexer.

<!-- book-sync: result_mux -->
<<< @/systems/brain/rtl/core/alu.sv#L116-L131

Pre-assigning `result = 32'd0` ahead of the `case (op)` statement inside [`result_mux`](../rtl/core/alu.sv#L116-L131) guarantees zero inferred latches across all sixteen 4-bit combinations, including the six reserved patterns.

### Verilator Simulation and Oracle Lockstep

To verify [`alu.sv`](../rtl/core/alu.sv) with zero hand-waving, [`Makefile`](../tb/Makefile) invokes **Verilator** with strict `-Wall` lint checks to compile our SystemVerilog into native C++ driven by Python async coroutines under **Cocotb**.
Every test vector drives `op`, `a`, and `b`, waits 1 ns for combinational propagation to settle, and asserts both `result` and `zero` against two independent references: a pure mathematical specification (`expected_alu`) and real instruction execution inside Chapter 1's [`Oracle`](../sim/oracle.py#L528-L1291).

<!-- book-sync: oracle_alu_eval -->
<<< @/systems/brain/tb/test_alu.py#L198-L214

As shown in [`oracle_alu_eval`](../tb/test_alu.py#L198-L214), each lockstep check packs `a` and `b` into registers `TEST_RS1` and `TEST_RS2`, encodes an authentic 32-bit RV32I `OPCODE_OP` machine word, and returns [`Oracle.step()`](../sim/oracle.py#L1194-L1273)'s `rd_val` so the caller can assert bit-for-bit equality against the simulated hardware wire output.

Six test coroutines in [`test_alu.py`](../tb/test_alu.py) exercise distinct hardware failure modes:
1. **Carry and Overflow Boundaries**: Full 32-bit ripple (`0xFFFF_FFFF + 1`), borrow (`0 - 1`), and signed overflow wraps (`INT32_MAX + 1`, `INT32_MIN - 1`).
2. **Signed and Unsigned Comparisons**: All 81 cross-pairs across nine signed/unsigned edge operands (including 0, 1, `INT32_MAX`, `INT32_MIN`, and `MASK32`), proving `SLT` (`sum[31] ^ signed_overflow`) and `SLTU` (`~carry_out`) match Python and `Oracle`.
3. **Exhaustive Barrel Shifter**: Every shift amount 0..31 across seven boundary patterns plus non-zero `b[31:5]` upper bits (`0x0000_0020`, `0xFFFF_FFE0`, `0xDEAD_BEE0`) confirming upper-bit masking.
4. **Bitwise Column Coverage**: Complete 2-bit truth-table nibbles (`0x5555_5555` versus `0x3333_3333`) and self-canceling `XOR` asserting `zero = 1`.
5. **Reserved Opcode Latch Guard**: Driving a non-zero `ALU_ADD` output immediately before each of the six unused 4-bit opcodes to prove zero latch retention.
6. **Seeded Randomized Lockstep**: One thousand deterministic random `(op, a, b)` trials plus 250 full `Oracle.step()` instruction comparisons.

Running `make -C systems/brain/tb MODULE=test_alu` passes all 6/6 Cocotb suites cleanly in 0.12 s with zero Verilator warnings.
Synthesizing [`alu.sv`](../rtl/core/alu.sv) with Yosys (`synth_gowin -top alu`) maps [`adder_subtractor`](../rtl/core/alu.sv#L63-L76) onto 33 hardwired Gowin carry slices (ALU cells), compiles [`barrel_shifter`](../rtl/core/alu.sv#L92-L111), bitwise gates, and [`result_mux`](../rtl/core/alu.sv#L116-L131) onto LUT4 and local multiplexer tiles, and confirms zero inferred latches or clocked memory elements.

::: info Upcoming in Chapter 2
This chapter continues in step `brain-03` (Sequential Logic) with clocked flip-flops, clock-period timing windows, a 32x32 register file, and constant sign extension.
:::
