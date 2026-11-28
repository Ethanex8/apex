# Chapter 2 Combinational and Sequential Logic

Chapter 1 defined the **Instruction Set Architecture**, or ISA, as an instruction-by-instruction software contract implemented in [`oracle.py`](../sim/oracle.py).
Turning that sequential Python specification into physical silicon starts by building circuits whose output voltages depend solely on their present input voltages, with zero stored history.
The first half of this chapter constructs the 32-bit combinational **Arithmetic Logic Unit**, or ALU, in [`alu.sv`](../rtl/core/alu.sv) together with its automated verification suite in [`test_alu.py`](../tb/test_alu.py).

## 1. Stateless Combinational Circuits

Every physical logic signal inside the `brain` processor travels along microscopic copper tracks carrying either a low voltage representing binary 0 or a high voltage representing binary 1.
Because no circuit can change wire voltages instantaneously, engineers separate digital hardware into stateless logic networks that continuously recompute answers and clocked memory cells that snapshot those answers at discrete ticks.

### Logic Gates and Multiplexers

A **combinational circuit** is a network of wire-connected switches whose steady output depends strictly on the current voltages applied to its inputs, never on past inputs.
Four elementary **boolean logic gates** implement the bitwise operations introduced in Chapter 1: an **AND gate** outputs 1 only when all inputs equal 1, an **OR gate** outputs 1 whenever at least one input equals 1, a **NOT gate** (**inverter**) flips 0 to 1 and 1 to 0, and a **NOR gate** (inverted OR) outputs 1 only when every input equals 0.
Combining AND, inverter, and OR gates builds an **Exclusive-OR gate** (**XOR gate**) outputting `(a & ~b) | (~a & b)` when its two inputs differ, and builds a **2-to-1 multiplexer** (**MUX**) outputting `(~sel & a) | (sel & b)` to select input `a` when `sel` is 0 or `b` when `sel` is 1.

Real transistors require a small, non-zero time interval to charge or discharge the copper wire capacitance attached to each gate output.
The worst-case time from any input transition until an output wire settles to its final valid voltage is the circuit's **propagation delay** ($t_{\text{pd}}$), governed by the slowest end-to-end chain of gates called the **critical path**.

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

As shown in the gate-level 2-to-1 MUX above, the upper path through `~sel` passes through three gates (Inverter, AND, then OR) while the lower `sel & b` path passes through only two (AND, then OR).
That extra inverter makes the path from `sel` through the inverter, upper AND gate, and OR gate to `y` the critical path that sets overall propagation delay $t_{\text{pd}}$.

### Combinational Logic in SystemVerilog

SystemVerilog describes hardware wires and gate networks structurally using the 4-state `logic` signal type, which models low `0`, high `1`, unknown `X`, and undriven `Z`, with wide vectors ordered from most significant index to least significant index as `logic [31:0]` for Bits 31..0.
Multi-bit constants specify width, base, and value explicitly (such as `1'b0` for a 1-bit binary zero or `32'd0` for a 32-bit decimal zero), braces concatenate signals (`{hi, lo}`), and nested braces replicate a bit across `N` wires (`{N{bit}}`).
Simple direct expressions use a **continuous assignment** (`assign`), acting like a permanent wire solder joint, while multi-branch conditional hardware uses an `always_comb` procedural block with immediate `=` assignments so synthesis tools build pure gate-and-multiplexer hardware.

Leaving an output wire unassigned along any conditional path inside an `always_comb` block creates a synthesis hazard called an **inferred latch**.
Because hardware cannot leave a driven wire undefined when an unhandled branch is active, the compiler inserts a **level-sensitive** storage element that passes inputs continuously while enabled and freezes its last output whenever the enable turns off, leaking stale state across operations.
Assigning an explicit default value at the top of every `always_comb` block and closing every `case` statement with a `default:` branch eliminates latch inference completely.

[`alu.sv`](../rtl/core/alu.sv) exposes five ports matching the RV32I integer datapath: two 32-bit operands `a` and `b`, a 4-bit operation selector `op` (selecting among the ten RV32I operations tabulated in Section 5.1), a 32-bit `result`, and a 1-bit `zero` flag indicating whether `result` equals zero so downstream branch comparisons avoid adding a separate equality comparator.

<!-- book-sync: alu["module alu".."ALU module port list"] -->
<<< @/systems/brain/rtl/core/alu.sv#L30-L36

Grouping those inputs and outputs inside one stateless module establishes an unambiguous hardware contract before any arithmetic block is implemented.
Every internal signal computed from `a`, `b`, and `op` settles in a single combinational pass without clocks or reset pins.

## 2. Binary Adders and Carry Propagation

Addition sits at the heart of every processor instruction, driving address offsets, loop increments, subtraction, and ordered comparisons.
Understanding how binary addition maps onto gates reveals why naive chaining slows down wide registers and how parallel lookahead logic breaks that bottleneck.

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

### Carry Generate and Propagate Lookahead

Eliminating that linear carry wait asks a simple local question at every bit column before any incoming carry $c_i$ arrives: can Bit $i$ predict what it does to a carry purely from $a_i$ and $b_i$?
Each column behaves in one of two active roles:
- **Carry Generate ($G_i = a_i \cdot b_i$)**: When both $a_i = 1$ and $b_i = 1$, column $i$ unconditionally produces outgoing carry $c_{i+1} = 1$ regardless of incoming carry $c_i$.
- **Carry Propagate ($P_i = a_i \oplus b_i$)**: When exactly one of $a_i$ or $b_i$ equals 1, column $i$ forwards incoming carry $c_i$ untouched to $c_{i+1}$ (and when both inputs equal 0, $G_i = P_i = 0$ kills any incoming carry).

Writing the outgoing carry $c_{i+1}$ of column $i$ in terms of those two precomputed flags gives the boolean recurrence $c_{i+1} = G_i \lor (P_i \cdot c_i)$.
Unrolling that recurrence from $c_0$ across a 4-bit group replaces serial ripple wires with direct parallel logic driven strictly by $c_0$ and the local $G_i, P_i$ signals.

For Bit 0, $c_1 = G_0 \lor P_0 c_0$ settles directly from primary inputs.
Substituting $c_1$ into $c_2 = G_1 \lor P_1 c_1$ expands the next stage into one two-level sum of products.

$$c_2 = G_1 \lor P_1 G_0 \lor P_1 P_0 c_0$$

Repeating that substitution through Bit 2 and Bit 3 produces $c_3$ and group carry-out $c_4$ simultaneously in constant gate depth without waiting for intermediate carries to ripple.

$$c_3 = G_2 \lor P_2 G_1 \lor P_2 P_1 G_0 \lor P_2 P_1 P_0 c_0$$

$$c_4 = G_3 \lor P_3 G_2 \lor P_3 P_2 G_1 \lor P_3 P_2 P_1 G_0 \lor P_3 P_2 P_1 P_0 c_0$$

Extending flat unrolled lookahead directly to 32 bits would require 33-input AND and OR gates whose electrical capacitance slows each gate dramatically.
Instead, wide 32-bit adders group 4-bit lookahead blocks hierarchically into a **carry-lookahead adder** tree, keeping gate input count (**fan-in**) small while cutting carry depth from $O(N)$ linear stages down to $O(\log N)$ logarithmic levels.

<CarryAdderVisualizer />

Toggling individual bits in the interactive visualizer above demonstrates how $15 + 1$ forces all four full adders to ripple sequentially while the lookahead network computes $G_i$ and $P_i$ simultaneously in one gate layer before resolving all four carries in parallel.

### Dedicated Carry Chains on FPGA Fabric

A **Field-Programmable Gate Array**, or FPGA, implements arbitrary combinational logic using small programmable truth-table memories called **Look-Up Tables**, or LUTs, connected through a general-purpose routing grid.
On our Gowin GW2A target chip, general routing wires between distant LUTs travel slower than logic evaluation inside a single cell.
To accelerate wide arithmetic without burning extra LUTs on a multi-level lookahead tree, chip architects wire a dedicated high-speed copper carry spine directly between adjacent logic cells, turning each cell into a hardwired carry-chain primitive.

Writing clean behavioral addition (`sum = a + b`, or widening by one bit to capture outgoing carry $c_{32}$) lets our open-source **Yosys** hardware compiler recognize the carry pattern automatically.
Synthesizing [`alu.sv`](../rtl/core/alu.sv) for the Gowin GW2A target maps the arithmetic carry chain onto dedicated Gowin carry cells with zero clocked memory cells and zero inferred latches, beating any hand-built LUT lookahead tree in both speed and area.

## 3. Unified Subtraction and Comparisons

Supporting `SUB`, signed `SLT`, and unsigned `SLTU` does not require building separate subtraction or magnitude-comparator blocks alongside the adder.
Extending the 32-bit adder by one carry-in bit and one extra output bit lets a single hardware unit perform addition, subtraction, and both RISC-V comparison semantics simultaneously.

### Shared Adder and Subtractor Datapath

Chapter 1 proved that negating a 32-bit two's-complement integer equals inverting every bit and adding one: $-b \equiv \bar{b} + 1 \pmod{2^{32}}$.
Because subtracting $b$ means adding $-b$, hardware toggles a control signal `is_sub` to invert all 32 bits of `b` (`b_eff = is_sub ? ~b : b`) and injects `is_sub` directly into Bit 0's carry-in.

Extending both operands to 33 bits (`{1'b0, a}` and `{1'b0, b_eff}`) prevents Bit 31's carry-out from dropping off the end of the word, capturing it in Bit 32 via `{carry_out, sum} = {1'b0, a} + {1'b0, b_eff} + {32'd0, is_sub}`.
When `op` selects addition (`ALU_ADD`, defined alongside the other operation constants in Section 5.1), `is_sub` equals 0, so the unit evaluates `a + b + 0` and writes the lower 32 bits into `sum`.
When `op` selects subtraction or comparison (`ALU_SUB`, `ALU_SLT`, or `ALU_SLTU`), `is_sub` equals 1, feeding `a + ~b + 1` through the exact same 33 hardwired Gowin carry cells.

### Unsigned Comparison from Carry Out

Examining the exact 33-bit integer sum before any 32-bit truncation explains why inverted carry-out computes unsigned less-than (`a < b`) with zero extra gates.
For any two unsigned 32-bit integers $a, b \in [0, 2^{32} - 1]$, bitwise inversion satisfies $\bar{b} = (2^{32} - 1) - b$ because every bit position contributes $1 - b_i$.

Substituting $\bar{b}$ into the 33-bit hardware sum gives an exact algebraic identity over ordinary integers:

$$S_{33} = a + \bar{b} + 1 = a + (2^{32} - 1 - b) + 1 = 2^{32} + (a - b)$$

Because $a - b$ lies within $[-(2^{32} - 1), +(2^{32} - 1)]$, the exact sum $S_{33}$ never exceeds $2^{33} - 1$ and splits cleanly across threshold $2^{32}$:
- **No Borrow ($a \ge b$)**: Since $a - b \ge 0$, we have $S_{33} = 2^{32} + (a - b) \ge 2^{32}$, forcing Bit 32 (`carry_out`) equal to 1 and `lt_unsigned = ~carry_out = 0`.
- **Borrow Required ($a < b$)**: Since $a - b < 0$, we have $S_{33} = 2^{32} + (a - b) < 2^{32}$, leaving Bit 32 (`carry_out`) equal to 0 and `lt_unsigned = ~carry_out = 1`.

Testing `a = 0` and `b = 1` confirms this rule concretely: $\bar{1} = 2^{32} - 2$ (`0xFFFF_FFFE`), so $S_{33} = 0 + (2^{32} - 2) + 1 = 2^{32} - 1$, giving `carry_out = 0` and `lt_unsigned = 1`.
Testing equal operands `a = 5` and `b = 5` gives $S_{33} = 5 + (2^{32} - 6) + 1 = 2^{32}$, setting `carry_out = 1` and `lt_unsigned = 0`.

### Signed Comparison and Overflow Correction

Checking only the result sign bit $N$ (`sum[31]`) of `a - b` works whenever the true signed difference fits inside $[-2^{31}, 2^{31} - 1]$, yet fails catastrophically whenever subtraction overflows 32-bit two's complement.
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

Selecting `0 vs INT32_MIN` in the interactive datapath above demonstrates the symmetric positive-overflow trap: $0 - (-2^{31}) = +2^{31}$ wraps past `INT32_MAX` into `0x8000_0000` (`sum[31] = 1`, so $N = 1$), yet $V = 1$ cancels $N$ cleanly so `lt_signed = 1 ^ 1 = 0`.
With all three outputs (`sum`, `lt_signed`, and `lt_unsigned`) derived, [`adder_subtractor`](../rtl/core/alu.sv#L63-L76) implements the entire arithmetic and comparison core inside 14 lines of combinational logic.

<!-- book-sync: adder_subtractor -->
<<< @/systems/brain/rtl/core/alu.sv#L63-L76

## 4. Single-Cycle Logarithmic Barrel Shifter

Besides addition and comparisons, RV32I executes three variable-distance bit shifts (`SLL`, `SRL`, `SRA`) by any shift count 0..31 in one clock cycle.
Designing that shifter highlights the stark hardware trade-off between multi-cycle iteration, brute-force wide multiplexers, and logarithmic decomposition.

### Shift Latency Versus Multiplexer Area

A simple shift register moves bits by one position per clock tick, taking up to 31 clock cycles to finish a single shift instruction behind variable latency.
Alternatively, wiring every output bit directly to a 32-to-1 multiplexer completes in one cycle, but since each 32-to-1 binary selection tree uses $16 + 8 + 4 + 2 + 1 = 31$ 2-to-1 switches, that direct wiring requires $32 \times 31 = 992$ 2-to-1 multiplexers per shift direction—nearly 3,000 multiplexers if left, logical right, and arithmetic right shifts were built separately.

### Five-Stage Binary Multiplexer Cascade

Representing the 5-bit shift count `shamt = b[4:0]` in binary decomposes any distance $k \in [0, 31]$ into five independent power-of-two moves:

$$k = 16 \cdot \text{shamt}_4 + 8 \cdot \text{shamt}_3 + 4 \cdot \text{shamt}_2 + 2 \cdot \text{shamt}_1 + 1 \cdot \text{shamt}_0$$

Wiring five stages of 32 2-to-1 multiplexers in series—shifting right by 1, 2, 4, 8, or 16 bits when the corresponding `shamt` bit is 1, or passing wires unchanged when 0—implements all 32 possible shift distances in $5 = \log_2 32$ multiplexer stages.
Total multiplexer count drops from 992 down to $5 \times 32 = 160$ 2-to-1 multiplexers, matching the critical-path depth of just five tiny 2-to-1 switches.
Reading only `b[4:0]` automatically ignores upper bits `b[31:5]`, enforcing RV32I's modulo-32 shift-count mask with zero extra comparison logic.

### Shared Shifter with Bit Reversal

Instead of duplicating a 160-multiplexer cascade for left shifts alongside right shifts, [`alu.sv`](../rtl/core/alu.sv) exploits symmetry: reversing a 32-bit word (`a[31-i]`), shifting right by $k$, and reversing the output wires produces the exact bit-for-bit left shift by $k$.
In SystemVerilog hardware synthesis, conditional bit reversal adds only one 32-bit 2-to-1 multiplexer layer at the input and one at the output, cutting total shifter multiplexers from 320 (two separate 5-stage cascades) down to 224 (160 shift-stage multiplexers plus 64 reversal multiplexers).

Selecting `fill_bit = (op == ALU_SRA) ? a[31] : 1'b0` injects 0 into vacated upper positions for both logical right (`SRL`) and reversed left (`SLL`) shifts, while replicating sign bit `a[31]` during arithmetic right shifts (`SRA`).

<BarrelShifterVisualizer />

The 8-bit 3-stage interactive schematic above traces each `shamt` bit through intermediate stage outputs `s0`, `s1`, and `s2`, showing how switching to `SLL` flips the input and output wire ordering around the exact same right-shift hardware.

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

Continuous assignment `zero = (result == 32'd0)` feeds a 32-input NOR reduction tree on the multiplexer output so branch comparisons can check equality cleanly on `SUB` or `XOR` results.

<AluDatapathExplorer />

Stepping through operations in the interactive datapath explorer above shows how all three sub-units compute in parallel while `result_mux` gates the active wire bundle onto `result` and updates `zero`.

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

Running `make -C systems/brain/tb MODULE=test_alu` passes all 6/6 Cocotb suites cleanly in 0.12 s with zero Verilator warnings, while Yosys `synth_gowin` confirms pure combinational synthesis onto 33 hardwired Gowin carry cells and zero latches.
