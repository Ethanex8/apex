# Chapter 2 Combinational and Sequential Logic
<!-- chapter-template: v1 -->

Every millisecond, the quadruped's `brain` processor executes thousands of instructions to sample joint sensors, clamp actuator commands, and stabilize balance inside a 50 MHz (20 ns) clock cycle.
Every arithmetic sum, bit shift, and branch comparison inside those instructions must race through physical silicon switches and settle before the next clock tick arrives.

After completing this chapter, you will be able to:
- Model voltage-controlled switches, complementary **CMOS** logic gates, and lumped $RC$ fan-in delay along a circuit's critical path.
- Map stateless logic onto **FPGA** lookup tables, logic tiles, and switch-matrix routing, and write latch-free combinational **SystemVerilog** (`always_comb`).
- Compare ripple-carry, hierarchical carry-lookahead, and dedicated FPGA carry-chain adders quantitatively.
- Unify subtraction, signed (`SLT`) and unsigned (`SLTU`) comparisons, and reversible logarithmic bit shifts inside one 32-bit **ALU**.
- Store and time processor state across clock ticks using flip-flops, setup/hold windows, a 32x32 register file, and instruction immediate wiring.

The first six sections construct and verify the stateless 32-bit **Arithmetic Logic Unit** (ALU) in [`alu.sv`](../rtl/core/alu.sv) and [`test_alu.py`](../tb/test_alu.py).
They move from physical transistor switches into programmable FPGA fabric, SystemVerilog synthesis, carry chains, unified comparators, and a reversible barrel shifter.
The final three sections add clocked flip-flops, setup/hold timing budgets, the dual-port register file in [`regfile.sv`](../rtl/core/regfile.sv), and immediate bit-slice wiring in [`imm_gen.sv`](../rtl/core/imm_gen.sv).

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

## 1. Stateless Combinational Circuits

Every logic signal inside `brain` travels along on-die metal wires carrying either low voltage (`0 V`) for binary 0 or supply voltage ($V_{\text{DD}}$) for binary 1.
Gate outputs take time to charge or discharge after inputs change, so a processor cannot read wires mid-transition.
Hardware therefore separates stateless gate networks that continuously recompute from clocked storage cells that capture settled outputs on discrete ticks.

### Switches, Transistors, and CMOS Gates

A **combinational circuit** wires voltage-controlled switches whose steady output depends strictly on present input voltages, never on past values.
Inside digital chips, each switch is a **Metal-Oxide-Semiconductor Field-Effect Transistor** (**MOSFET**), coming in opposite n-type (**nMOS**) and p-type (**pMOS**) polarities.
Arranging complementary pull-up and pull-down MOSFET teams builds **Complementary Metal-Oxide-Semiconductor** (**CMOS**) logic:
- An **nMOS** transistor pulls an output wire down to ground (GND, `0 V`) when its control input (**gate**) is HIGH (`1`).
- A **pMOS** transistor pulls upward to supply $V_{\text{DD}}$ (`1`) when its gate is LOW (`0`).

Wiring pMOS pull-ups above output wire `Y` and nMOS pull-downs below creates three **inverting primitive** gates:
- **NOT Gate (Inverter, 2 Transistors)**: One pMOS pulls `Y` HIGH when `a = 0`, and one nMOS pulls LOW when `a = 1`.
- **NAND Gate (4 Transistors)**: Two parallel pMOS switches pull HIGH if either input is 0, while two series nMOS switches pull LOW only when both inputs equal 1 (`~(a & b)`).
- **NOR Gate (4 Transistors)**: Two series pMOS switches pull HIGH only when both inputs equal 0, while two parallel nMOS switches pull LOW if either input equals 1 (`~(a | b)`).

To separate boolean gate algebra from integer $+$, this textbook writes $\land$ for AND, $\lor$ for OR, $\lnot$ for NOT, and $\oplus$ for XOR per the [Book Notation](../../../book/notation.md).
Because single CMOS stages naturally invert, non-inverting gates and compound selectors are **composite circuits** built by cascading inverting primitives or pairing complementary switch networks:

| Gate | Static CMOS Construction | Transistors |
| :--- | :--- | :---: |
| **AND** | Four-transistor NAND stage followed by a two-transistor inverter (`a = 1` and `b = 1`) | 6 |
| **OR** | Four-transistor NOR stage followed by a two-transistor inverter (`a = 1` or `b = 1`) | 6 |
| **Exclusive-OR** (**XOR**) | Complementary static CMOS gate pulling `Y = 1` when `a != b` | 12 |
| **2-to-1 Multiplexer** (**MUX**) | Complementary selector routing `a` when `sel = 0` or `b` when `sel = 1` (or 6 using direct pass switches) | 12 |

Each conducting channel resists current (**resistance**, $R$), while every transistor output (**drain**, capacitance $C_d$) plus its wire stores electric charge on **load capacitance** $C_{\text{load}}$.
Because series switches force current through one channel after another, $m$ series resistances add ($R_{\text{total}} = R_1 + \dots + R_m$).
Likewise, when $m$ parallel drains share output node `Y`, their capacitances add ($C_{\text{total}} = C_1 + \dots + C_m$).
Switching delay scales with the product $R_{\text{total}} \times C_{\text{total}}$ under this first-order lumped model, which assumes uniform per-transistor $R$ and $C_d$ directly at node `Y`.
The number of inputs wired into one gate stage is its **fan-in** $k$ (for instance, $k = 2$ on a 2-input NAND).

Click `NOT`, `NAND` (including fan-in `k = 2..4`), `NOR`, and `AND` in the CMOS visualizer to contrast one-stage inverting primitives against a two-stage composite AND gate:

<CmosGateVisualizer />

### Fan-In Scaling and Critical Paths

Extending a single NAND or NOR stage to fan-in $k$ stacks $k$ series transistors ($R_{\text{total}} = k R$).
It also hangs $k + 1$ drains on output node `Y`: all $k$ parallel transistors plus the output transistor of the series stack ($C_{\text{total}} = (k + 1) C_d$).
Doubling fan-in from $k = 2$ to $k = 4$ doubles resistance ($2R \to 4R$) and lifts drain count from $3 C_d$ to $5 C_d$, jumping lumped $RC$ delay from $6 R C_d$ to $20 R C_d$ ($3.33\times$).
Real internal stack capacitances steepen wide fan-in delay even further, which is why practical CMOS gates stay small.

Chaining gates from inputs to output `y` creates competing signal paths whose slowest end-to-end chain sets **propagation delay** ($t_{\text{pd}}$) along the **critical path**.
Here each **CMOS inverting stage** corresponds to one pull-up/pull-down transistor stage (so a 6-transistor AND or OR counts as two CMOS stages, whereas a logical gate box counts as one gate).

Inspect the discrete four-gate 2-to-1 MUX (20 transistors: one 2T NOT, two 6T ANDs, and one 6T OR) to compare its `~sel & a` critical path against `sel & b`:

<MuxCriticalPathDiagram />

Even when `sel = 1` selects the faster `b` branch, the structural `~sel & a` path (dashed red) remains the worst-case critical path setting $t_{\text{pd}}$.


**Takeaway**: CMOS resistance-capacitance fan-in limits push circuits toward shallow gate trees whose slowest end-to-end transistor chain fixes propagation delay $t_{\text{pd}}$.

## 2. Programmable FPGA Architecture and Combinational RTL

Custom silicon etches fixed transistor masks for one circuit.
Our Gowin GW2A **Field-Programmable Gate Array** (FPGA) fabric instead builds reconfigurable hardware from programmable memory cells, uniform logic tiles, and switchable wire grids.
Mapping every FPGA component directly onto Section 1's transistors, multiplexers, and $RC$ delay explains how SystemVerilog compiles onto silicon without custom fabrication.

### Configuration SRAM and Lookup Tables

Custom **Application-Specific Integrated Circuits** (**ASICs**) wire logic gates permanently in metal layers during factory manufacturing.
An FPGA instead builds general hardware configured by millions of volatile 1-bit **Static Random-Access Memory** (**SRAM**) cells loaded from a power-up **bitstream**.
Each **configuration SRAM** cell pairs two cross-coupled CMOS inverters (4 transistors) with 2 access switches (6 transistors total) to hold one steady bit while powered.

Rather than wiring discrete `AND`, `OR`, and `XOR` gates together at runtime, a programmable chip implements arbitrary truth tables using **lookup tables** (**LUTs**).
On our Gowin GW2A device, each 4-input lookup table (**LUT4**) stores all 16 rows of a 4-variable truth table inside 16 configuration SRAM cells.
Those 16 memory bits feed a 4-stage binary tree of 15 two-input multiplexers (`8 + 4 + 2 + 1 = 15`), built from Section 1's exact 2-to-1 MUX primitive.
Input bit `I0` steers the first 8 multiplexers to halve 16 candidate rows down to 8, `I1` halves 8 to 4, `I2` halves 4 to 2, and `I3` selects final output `F`.

Because every 4-input function travels through the same four multiplexer stages, gate transistor complexity disappears inside the table:
- A 6-transistor 2-input `AND` writes `[1]` only at rows matching `I1 = 1, I0 = 1`, occupying one LUT4.
- A 12-transistor 2-to-1 `MUX` selects `I0` when `I2 = 0` or `I1` when `I2 = 1` (written `I2 ? I1 : I0`) across the 16 SRAM bits, occupying one LUT4.
- A 24-transistor 3-input odd-parity `XOR` (`I2 ^ I1 ^ I0`) sets eight of the 16 SRAM bits to `1` (one per adjacent `I0` pair), fitting one LUT4.

Choosing $k = 4$ inputs balances logic capacity against exponential multiplexer growth across the chip.
An $n$-input LUT requires $2^n$ SRAM cells and $2^n - 1$ two-input multiplexers: LUT4 uses 16 bits, LUT6 jumps $4\times$ to 64 bits, and LUT8 jumps $16\times$ to 256 bits.
Most real circuit nodes depend on four or fewer signals, so wide 6-input or 8-input LUTs would leave most SRAM bits idle.
When a circuit genuinely needs 5 to 8 inputs, Gowin tiles pair neighboring LUT4 outputs through dedicated intra-tile merge multiplexers (`MUX2_LUT5` through `MUX2_LUT8`) instead of bloating every base cell.

Switch across `2-Input AND`, `2-Input XOR`, `2-to-1 MUX`, and `3-Input Odd Parity` and toggle `I3..I0` to trace the active SRAM cell through all four 2-to-1 MUX stages:

<FpgaLutVisualizer />

### Configurable Logic Tile Anatomy

Zooming out one level from an individual LUT4 reveals the repeating building block tiled across the chip, called a **Configurable Logic Tile** (Gowin's **Configurable Function Unit**, or **CFU**).
Each tile packs four **Configurable Logic Sections** (`CLS0` through `CLS3`) alongside an input-selection crossbar that taps surrounding routing wires.
Sections `CLS0` through `CLS2` each pair two LUT4s with hardwired carry logic and two optional 1-bit flip-flops, while `CLS3` supplies two combinational LUT4s without flip-flops.
One tile therefore provides 8 LUT4s and 6 flip-flops (`4:3` LUT-to-register ratio), scaling across 2,592 tiles on the GW2A-LV18 to 20,736 LUT4s and 15,552 flip-flops.

Inside `CLS0` through `CLS2`, each LUT4 output feeds both an optional 1-bit clocked storage register and a local **bypass multiplexer**.
One SRAM configuration bit steers that bypass MUX so `F` exits straight to routing (`sel = 0`) or registers on a rising clock edge (`sel = 1`).
Pairing LUT4s and registers directly inside the same slice turns a single tile into three hardware roles depending only on configuration bits:
- **Combinational and Pipelined Logic**: Individual LUT4s, `MUX2_LUT5`–`MUX2_LUT8` trees, or LUT-plus-register pipeline stages.
- **Dedicated Carry Arithmetic**: Fast column carry multiplexers (`CIN` to `COUT`) wired directly between adjacent sections for binary adders.
- **Distributed Memory**: Four LUT4 SRAM banks repurposed as a compact writable 16x4 memory cell when needed.

Select `4-In Combinational`, `Registered Output`, `5-In Merge (MUX2_LUT5)`, and `Carry-Chain Slice` to trace how configuration SRAM bits rewire `CLS0` inside one logic tile:

<FpgaLogicTileDiagram />

### Programmable Interconnect and Switch Matrices

Thousands of logic tiles sit inside a Manhattan grid of horizontal and vertical metal **routing tracks** grouped in tiered spans—single-tile neighbor hops, medium 2-to-4-tile spans, and long cross-chip buses.
At tile edges, a **Connection Box** (**CB**) uses programmable multiplexers to tap passing tracks into tile inputs and drive tile outputs back onto chosen tracks.
Where horizontal and vertical channels cross, a **programmable switch matrix** (**SM**) selects which track segments connect around corners or continue straight across.

Every programmable junction inside a switch matrix is built from **SRAM-controlled nMOS pass transistors** (paired with directional line buffers on long spans).
Applying Section 1's lumped $RC$ model explains why routing delay dominates FPGA timing budgets:
- **Series Switch Resistance ($R_{\text{sw}}$)**: Turning a pass transistor ON inserts its conducting channel resistance in series with the copper wire segment.
- **Parasitic Drain Capacitance ($C_{\text{sw}}$)**: Even OFF transistors attached to the same wire hang their drain capacitance onto that metal node.

Crossing a single inter-tile switch-matrix junction adds roughly 0.3–0.6 ns of $R_{\text{sw}} C_{\text{sw}}$ and wire delay, whereas an intra-tile local wire adds only tens of picoseconds.
Chaining just a few distant switch-matrix hops therefore takes longer than evaluating a 4-input LUT itself, which pushes placement tools to pack tightly coupled logic into neighboring tiles.

Select a routing preset or click individual SRAM bits (`WE`, `NS`, `WN`, `WS`, `EN`, `ES`) to see conducting nMOS channels route `West` while junction drains load the track:

<FpgaSwitchMatrixDiagram />

### Whole-Chip Floorplan and Hardened Resources

Building wide multipliers or kilobyte memories solely from LUT4s and switch matrices would consume hundreds of tiles and burn tens of nanoseconds in routing.
Modern FPGAs therefore embed dedicated custom-CMOS islands directly inside the programmable tile array, matching our Gowin GW2A-LV18 floorplan:
- **Programmable Tile Grid**: 2,592 logic tiles supplying 20,736 LUT4s and 15,552 flip-flops for flexible control logic, datapath muxes, and state machines.
- **46 Hardened Block SRAMs (BSRAM)**: Dedicated 18-Kbit static memory blocks arranged in columns (103.5 KB total) serving single-cycle instruction memory, data memory, and neural network weights.
- **48 Hardened 18x18 DSP Multipliers**: Dedicated custom-CMOS multiplier-accumulators computing fast products and Chapter 1's neural `mac` dot products in one cycle.
- **4 Phase-Locked Loops (PLLs) and Global Clock Tree**: Dedicated low-skew metal clock spines distributing `clk` simultaneously to all 15,552 flip-flops without traversing switch matrices.
- **8 Perimeter I/O Banks**: Programmable voltage translators (1.2 V to 3.3 V), pin drive buffers, and pad registers bridging the 1.0 V core fabric to external board traces.

Comparing fixed custom silicon against reconfigurable fabric clarifies why `brain` uses an FPGA for rapid prototyping while relying on hardened memory and DSP islands for speed:

| Hardware Dimension | Custom CMOS Silicon (ASIC) | Gowin GW2A FPGA Fabric |
| :--- | :--- | :--- |
| **Gate Implementation** | Fixed etched pMOS/nMOS transistor masks per gate | Uniform 16-bit SRAM LUT4s (four 2-to-1 MUX stages per lookup) |
| **Signal Interconnect** | Direct custom metal traces with zero switch resistance | Connection boxes and nMOS switch matrices ($0.3\text{–}0.6\text{ ns}$ per hop) |
| **Memory and Multiply** | Custom SRAM macros and multiplier trees anywhere on die | Hardened BSRAM (103.5 KB) and 18x18 DSP columns plus LUT memory |
| **Clock Distribution** | Tuned custom metal clock trees | Hardened PLLs feeding dedicated low-skew global clock spines |
| **Turnaround Cost** | Months and high mask cost; immutable after fabrication | Seconds to recompile an SRAM bitstream and test on real pins |

Toggle between `Inter-Tile Switch-Matrix Route` and `Intra-Tile Local Merge` on the chip floorplan to relate logic tiles, hardened columns, I/O banks, and switch matrices:

<FpgaFabricMatrixDiagram />

### Combinational SystemVerilog and FPGA Compilation

With physical FPGA hardware established, we express combinational hardware cleanly in **SystemVerilog** so tools map our equations directly onto LUT4s, local muxes, and carry spines.
SystemVerilog models combinational wires using the 4-state `logic` type (`0`, `1`, unknown `X`, and undriven `Z`), ordered MSB-first as `logic [31:0]` for Bits 31..0.
Exact bit-width constants use `<width>'<base><value>` notation, such as `1'b0` for a 1-bit binary zero or `32'd0` for a 32-bit decimal zero.
Simple wire equations use **continuous assignment** (`assign`) alongside the inline ternary multiplexer (`assign y = sel ? b : a;`), while multi-branch conditionals use an `always_comb` block with immediate `=` assignments.

Leaving an output unassigned along any branch inside `always_comb` creates an **inferred latch**, a level-sensitive memory cell that freezes its old value when the unassigned branch runs.
Assigning an explicit default at the top of `always_comb` (`y = 1'b0;`) and closing every `case` with `default:` prevents inferred latches completely.

[`alu.sv`](../rtl/core/alu.sv) declares five ports matching our 32-bit Base Integer (**RV32I**) datapath: operands `a` and `b`, selector `op`, `result`, and a 1-bit `zero` flag.

<!-- book-sync: alu["module alu".."ALU module port list"] -->
<<< @/systems/brain/rtl/core/alu.sv#L30-L36

Turning that SystemVerilog description into a working chip image runs through three deterministic build-time compilation stages before power-up:

```mermaid
flowchart TD
    SV["SystemVerilog RTL<br/>alu.sv, always_comb"] --> SYN["Yosys Synthesis<br/>LUT4, MUX2, Carry"]
    SYN --> PNR["nextpnr Place & Route<br/>Tiles + Switch Matrix"]
    PNR --> BIT["SRAM Bitstream<br/>Program GW2A-LV18"]
```

First, **synthesis** (**Yosys**) lowers Boolean expressions and `case` trees into Gowin lookup-table primitives (LUT4), intra-tile `MUX2_LUT5..8` trees, and carry cells.
Second, **place-and-route** (**nextpnr**) assigns each cell to a physical `(x, y)` tile and programs routing SRAM bits to meet our 20 ns (50 MHz) budget.
Third, bitstream packing serializes every LUT truth table, bypass bit, and switch-matrix bit into the configuration image loaded into the FPGA on boot.

**Takeaway**: An FPGA builds reconfigurable circuits from 16-bit SRAM LUT4 MUX trees, 8-LUT/6-DFF logic tiles, nMOS switch matrices, and hardened BSRAM/DSP islands, compiled from latch-free SystemVerilog into an SRAM bitstream.

## 3. Binary Adders and Carry Propagation

Addition drives address offsets, loop increments, subtraction, and ordered comparisons inside every instruction.
Mapping addition onto gates exposes why serial carry chaining slows wide words and why FPGAs ship dedicated carry spines.

### Half Adders and Full Adders

Adding two single bits $a_0$ and $b_0$ produces a 2-bit sum in $\{0, 1, 2\}$, which a **half adder** computes via sum $s_0 = a_0 \oplus b_0$ and outgoing carry $c_1 = a_0 \land b_0$.
[Chapter 1](01_isa_and_binary_arithmetic.md#binary-addition-and-carry-propagation) established that every higher column $i$ adds three bits obeying $a_i + b_i + c_i = s_i + 2c_{i+1} \in \{0, 1, 2, 3\}$.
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

Sum bit $s_i$ computes the 3-input odd-parity XOR, while $c_{i+1}$ asserts when both $a_i$ and $b_i$ equal 1 or when one equals 1 alongside incoming $c_i = 1$:

$$s_i = a_i \oplus b_i \oplus c_i, \qquad c_{i+1} = (a_i \land b_i) \lor (c_i \land (a_i \oplus b_i))$$

Setting $a_i = b_i = c_i = 1$ yields $s_i = 1 \oplus 1 \oplus 1 = 1$ and $c_{i+1} = (1 \land 1) \lor (1 \land 0) = 1$, matching $1 + 1 + 1 = 3$.

Toggle $a_i$, $b_i$, and $c_i$ in the schematic to watch two half adders and one OR gate build a full adder:

<HalfFullAdderDiagram />

### Ripple-Carry Delay Scaling

Wiring outgoing carry $c_{i+1}$ of Bit $i$ into Bit $i+1$ builds an $N$-bit **ripple-carry adder**.
That chain minimizes hardware area, yet every upper column must wait for its right-hand carry wire to settle.
Testing `0xFFFF_FFFF + 1` reveals the worst-case critical path across 32 columns: Column 0 emits $c_1 = 1$, and columns 1 through 31 each hold $a_i = 1, b_i = 0$, forcing one carry through every column.
With one full adder taking time $t_{\text{FA}}$, worst-case delay scales linearly as $t_{\text{ripple}} \approx N \, t_{\text{FA}}$ ($O(N)$), so an illustrative $t_{\text{FA}} = 0.3\text{ ns}$ puts a 32-bit ripple near $9.6\text{ ns}$.

Switch between `Worst-Case Ripple (15 + 1)` and `Equal-Bit Halt (12 + 12)` to contrast a full 4-stage carry chain against columns that never forward carries:

<RippleCarryVisualizer />

### Why Carry Lookahead Beats Ripple on Custom Silicon

Eliminating that serial wait asks what Bit $i$ can predict from $a_i$ and $b_i$ alone before $c_i$ arrives, splitting the column outcome into three roles:
- **Carry Generate ($G_i = a_i \land b_i$)**: Both inputs equal 1, so column $i$ originates $c_{i+1} = 1$ regardless of $c_i$.
- **Carry Propagate ($P_i = a_i \oplus b_i$)**: Exactly one input equals 1, so column $i$ forwards $c_i$ unchanged to $c_{i+1}$.
- **Carry Kill ($G_i = P_i = 0$)**: Both inputs equal 0, so column $i$ forces $c_{i+1} = 0$.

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

Adding 4-bit `1011` (11) and `0101` (5) with $c_0 = 0$ sets $G_0 = 1$ and $P_1 = P_2 = P_3 = 1$, resolving $c_1 = c_2 = c_3 = c_4 = 1$ simultaneously so $s_i = P_i \oplus c_i$ gives `0000` with carry-out 1 ($11 + 5 = 16$).

Flat unrolling to 32 bits requires a 33-input gate whose lumped $RC$ delay scales as $33 \times 34 R C_d = 1122 R C_d$ ($187\times$ a 2-input gate), wiping out the benefit over 32 ripple stages.
Instead, a **hierarchical carry-lookahead adder** (**CLA**) caps gate fan-in at five inputs across powers of 4 (or with a 2-way root at $N = 32$).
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

### Dedicated Carry Chains on FPGA Fabric

Custom silicon routes logarithmic lookahead trees over dedicated metal, whereas an FPGA's switch matrix penalizes every multi-tile hop.
In SystemVerilog, writing `a + b` directs **Yosys** to map addition onto hardwired **Gowin carry slices** stacked vertically by **place-and-route** (assigning tiles and routing channels) with zero switch-matrix hops between adjacent bits.
Four hardware pieces cooperate across the column:
- **Switch-Matrix Operand Delivery**: General routing delivers `a` and `b` into all $N$ slices simultaneously ($t_{\text{route\_in}}$), while a dedicated feed supplies `CIN[0]`.
- **Per-Slice Lookup Logic**: Each slice computes local $P_i = a_i \oplus b_i$ and $G_i = a_i \land b_i$ in one lookup pass ($t_{\text{LUT}}$).
- **Dedicated Carry Spine**: A hardwired carry multiplexer (`COUT = P_i ? CIN : G_i`) implements $c_{i+1} = G_i \lor (P_i \land c_i)$ along direct intra-column metal ($t_{\text{carry}}$ per bit).
- **Parallel Sum and Exit Slice**: Each slice computes `sum[i] = P_i ^ CIN` ($t_{\text{XOR}}$), while a zero-input top exit slice (`a=0, b=0`, giving `sum = CIN`) exports `COUT[N-1]` ($t_{\text{route\_out}}$).

With each hardwired carry hop $t_{\text{carry}}$ roughly 15 times faster than one switch-matrix hop ($t_{\text{switch}}$), total FPGA adder delay becomes:

$$T_{\text{FPGA-adder}}(N) = t_{\text{route\_in}} + t_{\text{LUT}} + N \, t_{\text{carry}} + t_{\text{XOR}} + t_{\text{route\_out}}$$

Counting both boundary routes ($t_{\text{route\_in}} + t_{\text{route\_out}} \approx 2\,t_{\text{switch}} \approx 30\,t_{\text{carry}}$) alongside 32 carry hops costs about $62\,t_{\text{carry}}$ plus LUT/XOR delay.
By contrast, a 3-level LUT4 lookahead tree traverses roughly six intermediate switch-matrix hops across its upward and downward levels alongside entry and exit routing.
Those eight switch hops alone cost about $8\,t_{\text{switch}} \approx 120\,t_{\text{carry}}$ before counting extra LUT lookups, making the dedicated carry chain faster on FPGA fabric.

Toggle `CIN[0]` and input bits in the FPGA carry-chain schematic to trace operand entry, local $P_i$/$G_i$ LUTs, the dedicated carry spine, and the exit slice:

<FpgaCarryChainVisualizer />

**Takeaway**: Hierarchical lookahead cuts carry delay from $O(N)$ to $O(\log N)$ on custom silicon, while FPGA carry spines beat general-routed lookahead trees by bypassing the switch matrix between adjacent bits.

## 4. Unified Subtraction and Comparisons

Supporting `SUB`, signed `SLT`, and unsigned `SLTU` needs neither a separate subtractor nor separate magnitude comparators.
Extending one 32-bit adder by one carry-in bit and one extra top output bit performs addition, subtraction, and both RISC-V comparisons on a single datapath.

### Shared Adder and Subtractor Datapath

[Chapter 1](01_isa_and_binary_arithmetic.md#unified-addition-negation-and-subtraction) showed that two's-complement negation inverts every bit and adds one: $-b \equiv \lnot b + 1 \pmod{2^{32}}$.
Hardware therefore toggles one control bit `is_sub` to invert `b` (`b_eff = is_sub ? ~b : b`) and injects `is_sub` into Bit 0's carry-in.
In SystemVerilog, braces `{hi, lo}` concatenate wires end to end, so padding both operands with a top zero bit captures Bit 31's carry-out inside Bit 32.
Evaluating `{carry_out, sum} = {1'b0, a} + {1'b0, b_eff} + {32'd0, is_sub}` computes both outputs in one addition.
When `is_sub = 0` (`ADD`), the spine evaluates `a + b`; when `is_sub = 1` (`SUB`, `SLT`, or `SLTU`), it evaluates `a + ~b + 1`.

Switch `is_sub` between `0` and `1` in the datapath diagram to see one wire steer both the inversion multiplexer and Bit-0 carry-in together:

<AdderSubtractorMuxDiagram />

### Unsigned Comparison from Carry Out

Unsigned comparison `SLTU` returns `1` when unsigned `a < b` and `0` otherwise, which our 33-bit subtractor extracts directly as `lt_unsigned = ~carry_out`.
Because bitwise inversion obeys $\lnot b = (2^{32} - 1) - b$ ([Chapter 1](01_isa_and_binary_arithmetic.md#unified-addition-negation-and-subtraction)), the exact 33-bit sum before truncation equals:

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
That algebraic identity matches [Chapter 1](01_isa_and_binary_arithmetic.md#equality-and-ordered-comparisons)'s sign-bit comparison theorem across all possible signed inputs.

Select `0 vs INT32_MIN` in the comparator flag diagram to watch $V = 1$ cancel the wrapped sign bit on $0 - (-2^{31})$:

<AluComparatorDiagram />

Together, [`adder_subtractor`](../rtl/core/alu.sv#L67-L80) produces `sum`, `lt_signed`, and `lt_unsigned` in 14 lines of combinational SystemVerilog:

<!-- book-sync: adder_subtractor -->
<<< @/systems/brain/rtl/core/alu.sv#L67-L80

**Takeaway**: One 33-bit adder/subtractor spine handles `ADD`, `SUB`, unsigned `SLTU` (via inverted carry-out), and signed `SLT` (via overflow-corrected sign bit) with only a few extra gates.

## 5. Logarithmic Barrel Shifter

RV32I executes three variable-distance bit shifts: logical left (`SLL`), logical right (`SRL`), and arithmetic right (`SRA`), across shift distances 0..31.
Stepping one bit per cycle wastes up to 31 clock ticks, whereas wiring direct 32-to-1 multiplexers per output bit costs $32 \times 31 = 992$ 2-to-1 switches per direction.

### Five-Stage Binary Multiplexer Cascade

Writing shift count `shamt = b[4:0]` in binary splits any shift $k \in [0, 31]$ into five power-of-two moves:

$$k = 16 \cdot \text{shamt}_4 + 8 \cdot \text{shamt}_3 + 4 \cdot \text{shamt}_2 + 2 \cdot \text{shamt}_1 + 1 \cdot \text{shamt}_0$$

Chaining five stages of 32 parallel 2-to-1 multiplexers covers all 32 distances in $5 = \log_2 32$ stages.
Stage $i$ shifts right by 1, 2, 4, 8, or 16 when its `shamt` bit is 1 and passes wires unchanged when 0.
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
Upper bits with $i + k \ge 32$ fall past index 31 while `fill_bit = 0` fills vacated low Bits $k-1..0$.
In SystemVerilog, `{N{bit}}` replicates one bit across `N` wires, and a constant-bound `for` loop inside `always_comb` instantiates parallel wire multiplexers spatially at synthesis time.
Reusing one right-shift cascade cuts total switches from 320 down to 224 (160 shift switches plus 64 reversal switches) at a cost of two extra multiplexer levels on the shifter critical path.

Trace the 8-lane `SLL` mode in the reversible shifter schematic to see outer bit-reversal crossovers wrap the `>>1`, `>>2`, and `>>4` stages:

<BarrelShifterVisualizer />

The [`barrel_shifter`](../rtl/core/alu.sv#L96-L115) block in [`alu.sv`](../rtl/core/alu.sv) uses local parameter `XLEN = 32` to implement all three shift instructions in 20 lines:

<!-- book-sync: barrel_shifter -->
<<< @/systems/brain/rtl/core/alu.sv#L96-L115

**Takeaway**: Binary decomposition shrinks variable shifts from $O(N^2)$ to $O(N \log N)$ switches in $\log_2 N$ stages, and bit-reversal input/output crossovers reuse that same cascade for left shifts.

## 6. Complete ALU Integration and Verification

Combining our 33-bit adder/subtractor, reversible 5-stage barrel shifter, and a 32-bit bitwise gate bank completes the combinational ALU.
Aligning its operation selector directly with RISC-V instruction bits keeps downstream decoding minimal while simulation checks lockstep equivalence against [Chapter 1](01_isa_and_binary_arithmetic.md)'s Python oracle.

### Four-Bit Operation Encoding and Multiplexer

Our selector packs two instruction fields into four bits as `op[3:0] = {alt, funct3}`, pairing 3-bit `funct3` (Bits 14..12) with modifier bit `alt`.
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

To verify [`alu.sv`](../rtl/core/alu.sv) rigorously, [`Makefile`](../tb/Makefile) compiles the SystemVerilog via **Verilator** (`-Wall`) into native C++ driven by Python coroutines under **Cocotb**.
Each test drives `op`, `a`, and `b`, then advances simulated time by 1 ns so Verilator evaluates all combinational wires.
It checks `result` and `zero` against pure Python math (`expected_alu`), and cross-checks `result` against real instruction execution using [`oracle_alu_eval`](../tb/test_alu.py#L130-L138):

<!-- book-sync: oracle_alu_eval -->
<<< @/systems/brain/tb/test_alu.py#L130-L138

Inside [`oracle_alu_eval`](../tb/test_alu.py#L130-L138), each check packs an authentic `OP` instruction word via `OP_TO_RV32I` and steps [`Oracle.step()`](../sim/oracle.py#L761-L801) to confirm bit-exact wire equality.
Because Verilator checks zero-delay functional equivalence, physical clock-period timing is verified separately after FPGA placement and routing.
Running `make -C systems/brain/tb MODULE=test_alu` tests carry/overflow corners (`0xFFFF_FFFF + 1`, `INT32_MIN - 1`), all 81 `SLT`/`SLTU` boundary pairs, shift distances 0..31, and bitwise truth tables.
It also drives randomized `Oracle` lockstep vectors and a reserved-opcode latch guard that places non-zero `ALU_ADD` output right before every unused `op` code.
Synthesis with Yosys (`synth_gowin -top alu`) maps [`adder_subtractor`](../rtl/core/alu.sv#L67-L80) onto the FPGA's dedicated carry-slice chain and compiles [`barrel_shifter`](../rtl/core/alu.sv#L96-L115) plus [`result_mux`](../rtl/core/alu.sv#L120-L135) onto LUT4 and local MUX tiles.
That netlist audit also confirms zero inferred latches and zero unintended clocked registers.

**Takeaway**: Encoding `op = {alt, funct3}` lets one stateless SystemVerilog module cover all ten RV32I ALU operations while Cocotb + Verilator lockstep and Yosys synthesis confirm functional equivalence and latch-free hardware mapping.

## 7. Clocked Storage and Setup/Hold Timing

Our combinational ALU recomputes continuously whenever wires `a`, `b`, or `op` toggle, so connecting its output directly back into its inputs would race uncontrollably around the loop.
To turn fast combinational logic into a disciplined instruction loop, `brain` captures settled results only on discrete ticks of a shared **clock** (`clk`) signal using edge-triggered **sequential circuits**.

### From Latches to Edge-Triggered Flip-Flops

A **D latch** is a **level-sensitive** cell built from cross-coupled gates that passes data input `D` to stored output `Q` while `clk = 1` and freezes `Q` when `clk = 0`.
Because `Q` tracks any change on `D` during `clk = 1`, wiring one latch output back through combinational gates creates an oscillation race.

Pairing a negative-level **master** latch (`clk = 0` transparent) with a positive-level **slave** latch (`clk = 1` transparent) builds a **rising-edge D flip-flop** (**DFF**).
While `clk = 0`, the master tracks `D` while the closed slave isolates `Q`; when `clk` rises from `0` to `1`, the master locks its bit and the slave publishes `Q`.
Because `D` cannot cross both latches simultaneously at any steady clock level, `Q` updates exclusively once per rising edge (**`posedge clk`**).

Step through the four clock phases to compare how a transparent D latch leaks high-phase changes whereas a rising-edge D flip-flop isolates `Q` after the tick:

<LatchVsFlipFlopDiagram />

### Clock Period, Setup, and Hold Windows

Capturing clean bits across chained flip-flops requires meeting two timing windows around every rising clock edge of period $T_{\text{clk}}$ (20 ns at 50 MHz).
A launching flip-flop (`Launch FF1`) drives output `Q1` after **contamination clock-to-Q delay** ($t_{\text{ccq}}$) and settles reliably by **propagation clock-to-Q delay** ($t_{\text{pcq}}$).
Downstream combinational logic adds a fastest short-path **contamination delay** ($t_{\text{cd}}$) and a slowest critical-path **propagation delay** ($t_{\text{pd}}$) before reaching input `D2` of a capturing flip-flop (`Capture FF2`).

For `Capture FF2` to sample the intended bit reliably, `D2` must stop changing at least **setup time** ($t_{\text{setup}}$) before the rising clock edge.
At edge $T_{\text{clk}}$, `D2` must hold its captured bit until $T_{\text{clk}} + t_{\text{hold}}$ (**hold time**), while new data launched from `Launch FF1` reaches `D2` at $T_{\text{clk}} + t_{\text{ccq}} + t_{\text{cd}}$:

$$T_{\text{clk}} \ge t_{\text{pcq}} + t_{\text{pd}} + t_{\text{setup}}, \qquad t_{\text{ccq}} + t_{\text{cd}} \ge t_{\text{hold}}$$

Using representative 50 MHz parameters ($T_{\text{clk}} = 20.0\text{ ns}$, $t_{\text{pcq}} = 0.8\text{ ns}$, $t_{\text{pd}} = 12.5\text{ ns}$, $t_{\text{setup}} = 0.7\text{ ns}$) puts worst-case arrival at $0.8 + 12.5 = 13.3\text{ ns}$, leaving $+6.0\text{ ns}$ of **setup slack** before the $20.0 - 0.7 = 19.3\text{ ns}$ deadline.
With $t_{\text{ccq}} = 0.3\text{ ns}$, $t_{\text{cd}} = 1.2\text{ ns}$, and $t_{\text{hold}} = 0.6\text{ ns}$, the fastest path reaches `D2` at $1.5\text{ ns}$, clearing the $0.6\text{ ns}$ hold window by $+0.9\text{ ns}$.

Those two bounds behave asymmetrically: lengthening $T_{\text{clk}}$ (slowing the clock) repairs a setup violation, whereas $T_{\text{clk}}$ appears on both sides of $T_{\text{clk}} + t_{\text{ccq}} + t_{\text{cd}} \ge T_{\text{clk}} + t_{\text{hold}}$ and cancels out.
If a short wire lets $t_{\text{ccq}} + t_{\text{cd}} < t_{\text{hold}}$ ($0.3 + 0.1 = 0.4\text{ ns} < 0.6\text{ ns}$), new data corrupts the prior sample right at the clock edge regardless of clock speed.

Adjust `T_clk`, `t_pd`, and `t_cd` or click the presets to see why slowing the clock rescues setup violations while hold violations remain clock-independent:

<ClockTimingBudgetVisualizer />

### Non-Blocking Sequential Assignment in SystemVerilog

SystemVerilog models edge-triggered registers inside an `always_ff @(posedge clk)` block using **non-blocking assignment** (`<=`) rather than the immediate blocking assignment (`=`) used in `always_comb`.
An `always_ff` block evaluates all right-hand-side expressions at the rising clock edge first, then commits every left-hand-side register simultaneously after all reads finish.

Suppose two flip-flops `q1` and `q2` form a 2-stage shift register driven by `d = 1` while initially holding `q1 = 0, q2 = 0`:

| Assignment Form Inside `always_ff` | Evaluation at First `posedge clk` | Resulting `(q1, q2)` | Hardware Behavior |
| :--- | :--- | :---: | :--- |
| Non-blocking (`q1 <= d; q2 <= q1;`) | Reads old `d = 1` and old `q1 = 0`, then updates both | `(1, 0)` | True two-stage pipeline |
| Blocking (`q1 = d; q2 = q1;`) | Overwrites `q1 = 1` immediately, so `q2` reads new `q1` | `(1, 1)` | Collapses stage `q1` away |

Using `<=` strictly inside `always_ff` and `=` strictly inside `always_comb` ensures simulation matches real parallel flip-flop capture order on every clock edge.

**Takeaway**: Master-slave D flip-flops isolate state between rising edges, imposing a clock-dependent maximum-delay setup bound alongside a clock-independent minimum-delay hold bound, modeled faithfully with `<=` inside `always_ff`.

## 8. Dual-Port Register File and FPGA Memory Synthesis

[Chapter 1](01_isa_and_binary_arithmetic.md#program-counter-hardwired-zero-and-abi-roles) defined the processor's 32 architectural integer registers (`x0`–`x31`) with `x0` permanently zero and `x1`–`x31` writable.
Turning that contract into silicon pairs synchronous storage from Section 7 with two combinational read multiplexers and targeted FPGA memory synthesis.

### Dual-Port Read, Clocked Write, and Hardwired Zero

Every RV32I arithmetic or store instruction can read up to two source registers (`rs1`, `rs2`) and commit one result (`rd`) within a single cycle.
[`regfile.sv`](../rtl/core/regfile.sv) therefore exposes two independent 5-bit read addresses (`rs1`, `rs2`) driving combinational outputs (`rdata1`, `rdata2`), alongside one clocked write port (write enable `we`, destination index `rd`, and write data `wdata`).

By design, [`regfile.sv`](../rtl/core/regfile.sv) omits combinational write-through forwarding from `wdata` directly to `rdata1` or `rdata2`.
In a single-cycle `addi x1, x1, 1` path (`rdata1 -> ALU -> wdata`), forwarding `wdata` back into `rdata1` would close a combinational loop inside one cycle.
Keeping reads strictly **read-before-write** breaks that loop so the ALU always adds `1` to the pre-edge value of `x1` and `always_ff` commits the sum at the rising edge.

Stage `addi x1, x1, 1` or a write targeting `x0` in the explorer, observe combinational reads before the edge, and click `Tick Rising Edge` to commit synchronous state:

<RegfileExplorer />

Inside module [`regfile`](../rtl/core/regfile.sv#L35-L63), one `always_ff @(posedge clk)` block guards writes to nonzero destinations (`rd != 5'd0`), while `always_comb` resolves `x0` to `32'd0` on both read ports:

<!-- book-sync: REG_ZERO..regfile_read -->
<<< @/systems/brain/rtl/core/regfile.sv#L46-L61

Because `REG_ZERO = 5'd0` blocks writes to slot 0 and muxes reads of slot 0 to `32'd0`, register `x0` stays immutably zero under every legal or faulty write attempt.

### FPGA Lookup-Table RAM vs. Flip-Flop Arrays

[`regfile.sv`](../rtl/core/regfile.sv) omits an active-low synchronous reset port (`rst_n`, where `_n` marks active-low reset triggered at `0`), matching RISC-V hardware initialized by startup code.
Each Gowin LUT4 stores 16 bits of truth-table memory, so **distributed LUT-RAM** groups four LUT4s into a 16x4 simple one-write, one-read (`1W1R`) `RAM16SDP4` cell with combinational reads.
Duplicating two `RAM16SDP4` banks sharing one write port supplies `rs1` and `rs2` simultaneously, and omitting `rst_n` matches each cell's lack of a global clear pin.
Distributed LUT-RAM combines the zero-cycle combinational reads of flip-flops with compact fabric area, avoiding BRAM's one-cycle read wait:

| Register Storage Implementation | Gowin FPGA Primitives Used | Read Timing | Bulk Reset Support | Tradeoff Summary |
| :--- | :--- | :--- | :--- | :--- |
| **Flip-Flop Array** (`always_ff` with `rst_n`) | Discrete 1-bit DFFs + wide LUT4 read muxes | Combinational (`0` cycles) | Instant hardware clear | High logic and routing area |
| **Distributed LUT-RAM** (no bulk reset) | Four LUT4s per `RAM16SDP4` (16x4 `1W1R`), duplicated for two read ports (`2R`) | Combinational (`0` cycles) | Firmware-initialized | Compact fabric area, zero read wait |
| **Block RAM** (hardened BRAM tile) | Dedicated SRAM blocks | Synchronous (`1` clock cycle) | Initialized or cleared via loop | Saves LUTs, breaks single-cycle reads |

Across 32 registers (two 16-entry depths) by eight 4-bit slices, `synth_gowin` maps the duplicated read banks to 32 `RAM16SDP4` primitives and shallow `MUX2_LUT5`..`MUX2_LUT7` trees.
Hardened BRAM tiles, by contrast, add a one-cycle synchronous read delay, so we reserve them for instruction and data memories later.

**Takeaway**: Guarding synchronous writes with `we && (rd != 5'd0)`, keeping reads strictly pre-edge, and omitting bulk register-file reset allows compact FPGA LUT-RAM synthesis without single-cycle combinational loops.

## 9. Immediate Bit-Slice Wiring and Sequential Verification

ALU instructions, memory offsets, and branch targets frequently replace the second register `rdata2` with a constant embedded inside the 32-bit instruction word.
Extracting that constant in parallel with register reads requires zero arithmetic gates—only pure bit-slice wiring into one opcode multiplexer.

### Wiring Five RISC-V Immediate Formats in Hardware

[Chapter 1](01_isa_and_binary_arithmetic.md#widening-narrow-signed-and-unsigned-integers) proved why copying top sign bit $b_{k-1}$ across upper bits preserves exact two's-complement value, and [Chapter 1](01_isa_and_binary_arithmetic.md#bitfield-layouts-and-offset-reach) mapped all six RISC-V instruction formats.
In hardware, [`imm_gen.sv`](../rtl/core/imm_gen.sv) replicates `insn[31]` across upper wires and permutes each format's payload slices directly to the output:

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
Extending Section 6's combinational testbench into clocked time, [`test_regfile_imm.py`](../tb/test_regfile_imm.py) launches a 20 ns (50 MHz) Cocotb `Clock` coroutine (`CLK_PERIOD_NS = 20`) and checks both **pre-edge** stability and **post-edge** capture:

<!-- book-sync: test_regfile_write_enable_and_edge_timing['dut.rf_rs1.value = WRITE_TEST_REG'..'assert post_edge == PAT_X5_NEW'] -->
<<< @/systems/brain/tb/test_regfile_imm.py#L286-L299

Seven automated Cocotb tests in `make -C systems/brain/tb MODULE=test_regfile_imm` exercise every invariant across three groups:
1. **Hardwired Zero & Register Isolation**: Confirms `x0` ignores `we = 1` writes, `x1`–`x31` retain distinct patterns without address aliasing, and dual read ports handle matching or distinct indices.
2. **Pre-Edge Isolation & Shadow Lockstep**: Verifies `we = 0` holds state, staged `wdata` stays invisible before `posedge rf_clk`, and 500 random cycles match Python before and after every edge.
3. **Immediate Boundaries & Oracle Equivalence**: Tests negative/positive extremes across all five formats, checks non-immediate/reserved opcodes after all-ones inputs (zero latch retention), and compares 500 randomized instructions against [`Oracle`](../sim/oracle.py#L373-L819).

For `Oracle` lockstep, byte memory operations (`LB`, `SB`) test unaligned and boundary 12-bit offsets without word-alignment traps, while writeback checks target non-zero `rd`.
Similarly, `JALR`, `BRANCH`, and `JAL` check `Oracle.step()` on 4-byte-aligned targets, because [`Oracle._jump_to`](../sim/oracle.py#L609-L617) traps 2-byte offsets under 32-bit instruction alignment while `isa.decode_imm` checks all immediate bits (including 2-byte offsets).
Finally, running Yosys (`synth_gowin -top regfile` and `synth_gowin -top imm_gen` with `check -assert`) confirms zero latches across both designs and verifies that [`regfile.sv`](../rtl/core/regfile.sv) maps directly to `RAM16SDP4` distributed LUT-RAM primitives.

**Takeaway**: Pure bit-slice routing extracts all five RISC-V immediates with zero arithmetic gates, while pre-edge/post-edge Cocotb clocking, `Oracle` lockstep, and Yosys synthesis confirm sequential correctness and clean FPGA mapping.

## Key Ideas

Core mental models and hardware invariants across combinational and sequential CPU building blocks:

- **Lumped $RC$ fan-in limits**: Series transistors add resistance ($k R$) and parallel drains add capacitance ($(k+1) C_d$), making wide single-stage gates quadratically slower and pushing circuits toward shallow trees.
- **FPGA LUT4 MUX trees**: Each 16-bit SRAM LUT4 unfolds into 15 two-input multiplexers across 4 stages, giving every $\le 4$-input function identical lookup latency inside 8-LUT/6-DFF logic tiles.
- **Switch-matrix $RC$ routing dominance**: Crossing an SRAM-gated nMOS switch matrix inserts series resistance ($R_{\text{sw}}$) and drain capacitance ($C_{\text{sw}}$), making inter-tile hops slower than LUT evaluation and motivating hardened BSRAM/DSP islands.
- **Why FPGAs ship carry spines**: Custom silicon builds $O(\log N)$ lookahead trees, whereas FPGAs wire hardwired column carry multiplexers that bypass the programmable switch matrix between adjacent bits.
- **One 33-bit adder/subtractor**: Toggling `is_sub` reuses one carry spine for `ADD`, `SUB`, `SLTU` (`~carry_out`), and `SLT` (`sum[31] ^ signed_overflow`).
- **Mirror-reversible barrel shifter**: Five power-of-two stages cut shifter area from 992 to 160 switches, and outer bit-reversal crossovers reuse that right-shift cascade for `SLL`.
- **Setup vs. hold timing asymmetry**: Slowing $T_{\text{clk}}$ cures setup violations ($T_{\text{clk}} \ge t_{\text{pcq}} + t_{\text{pd}} + t_{\text{setup}}$), whereas hold margin ($t_{\text{ccq}} + t_{\text{cd}} \ge t_{\text{hold}}$) is clock-independent and depends only on minimum path delay.
- **Read-before-write register file & LUT-RAM**: Omitting combinational write-through prevents same-cycle feedback loops, and omitting bulk register-file reset lets FPGA synthesis map `x1`–`x31` onto compact `RAM16SDP4` LUT-RAM.
- **Latch-free combinational blocks**: Pre-assigning defaults ahead of `case` statements in `alu.sv` and `imm_gen.sv` ensures pure wire/MUX synthesis alongside `always_ff` non-blocking (`<=`) state updates.

## Check Your Understanding

Verify your grasp of each mechanism and tradeoff by answering these questions and checking the linked section:

1. Why does doubling CMOS gate fan-in from $k = 2$ to $k = 4$ increase delay by more than $2\times$ under the lumped $RC$ model? ([Fan-In Scaling and Critical Paths](#fan-in-scaling-and-critical-paths))
2. Why does a dedicated FPGA carry chain outperform a switch-matrix-routed LUT4 carry-lookahead tree at 32 bits even though lookahead has $O(\log N)$ gate depth? ([Dedicated Carry Chains on FPGA Fabric](#dedicated-carry-chains-on-fpga-fabric))
3. How does a single 5-stage right-shift cascade execute logical left shifts (`SLL`) without duplicating the 160 shift multiplexers? ([Shared Shifter with Bit Reversal](#shared-shifter-with-bit-reversal))
4. Why does slowing the system clock frequency fix a setup-time violation yet never fix a hold-time violation? ([Clock Period, Setup, and Hold Windows](#clock-period-setup-and-hold-windows))
5. Why would adding combinational write-through forwarding from `wdata` to `rdata1` inside `regfile.sv` break a single-cycle `addi x1, x1, 1` instruction? ([Dual-Port Read, Clocked Write, and Hardwired Zero](#dual-port-read-clocked-write-and-hardwired-zero))
6. Why does `regfile.sv` omit a bulk hardware `rst_n` signal, and how does that choice change FPGA synthesis? ([FPGA Lookup-Table RAM vs. Flip-Flop Arrays](#fpga-lookup-table-ram-vs-flip-flop-arrays))
