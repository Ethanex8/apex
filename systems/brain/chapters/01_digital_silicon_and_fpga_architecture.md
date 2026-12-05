# Chapter 1 Digital Silicon and FPGA Architecture
<!-- chapter-template: v1 -->

Every millisecond, our quadruped's `brain` processor samples joint sensors, evaluates neural weights, and updates actuator targets by stepping through instructions on a 20 ns (50 MHz) clock tick.
Every calculation inside that chip reduces to microscopic voltage switches charging wires, trapping bits in feedback loops, and reading dense static memory arrays.
Rather than treating digital hardware as black boxes, we build every layer up from individual transistors before mapping designs onto our reprogrammable Gowin GW2A **Field-Programmable Gate Array** (**FPGA**).

After completing this chapter, you will be able to:
- Wire complementary **MOSFET** switches into inverting **CMOS** primitives and composite gates, model lumped $RC$ fan-in delay, and express combinational circuits in SystemVerilog.
- Construct bistable SR latches, **CMOS** transmission-gate D latches, rising-edge master-slave flip-flops, and finite-state machines with clean setup and hold timing budgets.
- Trace read and write currents inside a six-transistor **SRAM** bitcell and scale rows, decoders, and read/write ports across addressable memory arrays.
- Map SystemVerilog modules through lookup tables, complete dual-register logic tiles, switch matrices, and hardened memory/multiplier islands onto an FPGA bitstream.

We begin with stateless CMOS switches and combinational SystemVerilog, add feedback latches, flip-flops, timing windows, and state machines, build transistor-level SRAM arrays, and finish by assembling all three primitives into a complete FPGA fabric.

## 1. Transistors, CMOS Gates, and Combinational Verilog

Digital circuits represent binary `0` and `1` as two clean voltage rails: ground (`0 V`) for logic `0` and supply voltage $V_{\text{DD}}$ (for example, `1.0 V` inside an FPGA core) for logic `1`.
Wiring voltage-controlled switches between those two rails builds fast logic gates whose steady outputs depend strictly on present inputs.

### MOSFET Switches and Complementary CMOS Gates

A **combinational circuit** computes outputs solely from current input voltages with zero dependence on past history.
Inside modern silicon, each switch is a **Metal-Oxide-Semiconductor Field-Effect Transistor** (**MOSFET**) with three terminals—source, **drain**, and an insulated control **gate**—built in two opposite polarities:
- An **nMOS** transistor pulls an output node down toward `0 V` when its gate input is HIGH (`1`) and opens when its gate is LOW (`0`).
- A **pMOS** transistor pulls an output node up toward $V_{\text{DD}}$ when its gate input is LOW (`0`) and opens when its gate is HIGH (`1`).

Pairing pMOS pull-up switches above output `Y` with nMOS pull-down switches below forms **Complementary Metal-Oxide-Semiconductor** (**CMOS**) logic.
Because pMOS switches pass `1` strongly and nMOS switches pass `0` strongly, single CMOS stages naturally invert their inputs, creating three **inverting primitives**:
- **NOT Gate (Inverter, 2 Transistors)**: One pMOS pulls `Y` HIGH when `a = 0`, and one nMOS pulls `Y` LOW when `a = 1`.
- **NAND Gate (4 Transistors)**: Two parallel pMOS switches pull HIGH if either input is `0`, while two series nMOS switches pull LOW only when both inputs equal `1`.
- **NOR Gate (4 Transistors)**: Two series pMOS switches pull HIGH only when both inputs equal `0`, while two parallel nMOS switches pull LOW if either input equals `1`.

To keep boolean gate algebra visually distinct from integer addition ($+$), this textbook writes $\land$ for AND, $\lor$ for OR, $\lnot$ for NOT, and $\oplus$ for XOR per the [Book Notation](../../../book/notation.md).
Non-inverting functions and data selectors are **composite circuits** built by cascading inverting primitives or pairing complementary pass switches:

| Gate | Static CMOS Construction | Transistors |
| :--- | :--- | :---: |
| **AND** | Four-transistor NAND stage followed by a two-transistor inverter (`a = 1` and `b = 1`) | 6 |
| **OR** | Four-transistor NOR stage followed by a two-transistor inverter (`a = 1` or `b = 1`) | 6 |
| **Exclusive-OR** (**XOR**) | Complementary static CMOS network driving `Y = 1` when `a != b` | 12 |
| **2-to-1 Multiplexer** (**MUX**) | Complementary switch selector passing `a` when `sel = 0` or `b` when `sel = 1` | 12 |

Every conducting MOSFET channel resists current (**resistance** $R$), while each transistor drain (capacitance $C_d$) and wire stores charge on **load capacitance** $C_{\text{load}}$.
Because series switches force current through one channel after another, $m$ series resistances add ($R_{\text{total}} = R_1 + \dots + R_m$).
Likewise, $m$ parallel drains tied to output `Y` add capacitance ($C_{\text{total}} = C_1 + \dots + C_m$).
Under this first-order lumped $RC$ model, switching delay scales with the product $R_{\text{total}} \times C_{\text{total}}$.
The number of inputs feeding one gate stage is its **fan-in** $k$ (so a 2-input NAND has $k = 2$).

Click `NOT`, `NAND` (including fan-in `k = 2..4`), `NOR`, and `AND` in the visualizer to contrast single-stage primitives against a two-stage composite gate:

<CmosGateVisualizer />

### Expressing Gates and Muxes in SystemVerilog

Rather than sketching millions of transistors by hand, hardware engineers describe circuits in a **Hardware Description Language** (**HDL**) such as SystemVerilog.
In SystemVerilog, combinational signals use the 4-state `logic` type (`0`, `1`, unknown `X`, and undriven `Z`), ordered most-significant-bit-first (MSB-first) as `logic [N-1:0]` for an $N$-bit bus.
Literal constants write exact width and base using `<width>'<base><value>`, such as `1'b0` (1-bit binary zero) or `4'hA` (4-bit hexadecimal `1010`).

Simple wire equations use **continuous assignment** (`assign`) with bitwise operators (`~`, `&`, `|`, `^`) and the ternary multiplexer (`sel ? b : a`):

```systemverilog
logic a, b, sel, y_nand, y_xor, y_mux;

assign y_nand = ~(a & b);       // 4-transistor NAND primitive
assign y_xor  = a ^ b;          // 12-transistor XOR composite gate
assign y_mux  = sel ? b : a;    // 2-to-1 multiplexer selecting b when sel == 1
```

Each `assign` describes a physical circuit running continuously in parallel, never a sequential instruction executed top to bottom.
For multi-branch selectors or truth tables, SystemVerilog wraps immediate blocking assignments (`=`) inside an `always_comb` block:

```systemverilog
always_comb begin
    y = 1'b0;                   // Default value guarantees every branch drives y
    case (sel_2bit)
        2'b00: y = in0;
        2'b01: y = in1;
        2'b10: y = in2;
        default: y = in3;
    endcase
end
```

Setting an explicit default ahead of `case` and supplying a `default:` branch guarantees every input combination drives `y` purely from present inputs.

### Fan-In Scaling and Critical Paths

Extending a single NAND or NOR stage to fan-in $k$ stacks $k$ series transistors ($R_{\text{total}} = k R$).
It also hangs $k + 1$ drains on output `Y` ($k$ parallel transistors plus one end of the series stack, giving $C_{\text{total}} = (k + 1) C_d$).
Raising fan-in from $k = 2$ to $k = 4$ doubles resistance ($2R \to 4R$) and lifts drain count from $3 C_d$ to $5 C_d$, jumping lumped $RC$ delay from $6 R C_d$ to $20 R C_d$ ($3.33\times$).
Internal capacitances between series transistors slow wide stages even more, so practical CMOS gates stay small and build wide logic as shallow trees.

When gates chain from inputs to output `y`, the slowest end-to-end signal path sets the circuit's **propagation delay** ($t_{\text{pd}}$) along its **critical path**.
Because a 6-transistor AND or OR combines one 4T inverting stage with a 2T inverter, each counts as two **CMOS inverting stages**.

Inspect the discrete four-gate 2-to-1 MUX (20 transistors: one 2T NOT, two 6T ANDs, and one 6T OR, versus Section 1.1's 12T pass-switch variant) below.
Compare its 3-gate (5 CMOS inverting stages) `~sel & a` path against the 2-gate (4 CMOS inverting stages) `sel & b` branch:

<MuxCriticalPathDiagram />

Even when `sel = 1` activates the 2-gate `b` branch, the 3-gate `~sel & a` chain (dashed red) remains the structural worst-case path fixing $t_{\text{pd}}$.

**Takeaway**: Complementary nMOS and pMOS networks trade wide fan-in $RC$ delay for shallow gate trees, which we specify concisely in SystemVerilog using `assign` and default-initialized `always_comb` blocks.

## 2. CMOS Latches, Flip-Flops, and Sequential Verilog

Combinational circuits forget their past the instant an input changes.
To hold processor state, sample sensors once per clock tick, and run multi-step controllers, hardware bends CMOS outputs back into inputs inside **sequential circuits** synchronized to a periodic **clock** (`clk`).

### Cross-Coupled Feedback and the SR Latch

Wiring two CMOS inverters in a closed ring—`Inv1`'s output driving `Inv2`'s input and `Inv2`'s output driving `Inv1`'s input—creates a **bistable** loop with two stable states (`Q = 1, ~Q = 0` or `Q = 0, ~Q = 1`).
Once nudged onto either state, each inverter actively reinforces the other against noise as long as power remains on.

Replacing those inverters with two cross-coupled 2-input NOR gates adds explicit Set (`S`) and Reset (`R`) inputs, forming an **SR latch** (8 transistors).
Setting `S = 1, R = 0` forces `~Q = 0` and drives `Q = 1`.
Setting `S = 0, R = 1` forces `Q = 0` and resets `~Q = 1`.
Returning both inputs to `S = 0, R = 0` locks the stored bit inside the feedback loop.
Asserting `S = 1, R = 1` drives both outputs to `0`, breaking `Q != ~Q` and creating an unpredictable race if both release together.

Follow how the two NOR gates reinforce `Q` and `~Q` in a cross-coupled SR feedback loop:

```mermaid
flowchart TD
    R(["R"]) --> N1["Top NOR"]
    S(["S"]) --> N2["Bottom NOR"]
    N1 --> Q(["Q"])
    N2 --> QN(["~Q"])
    Q -->|feedback| N2
    QN -->|feedback| N1
```

### CMOS D Latches and Master-Slave Flip-Flops

To avoid the forbidden `S = R = 1` state and control when a single data wire `D` enters the loop, CMOS circuits pair an nMOS (`clk`) and a pMOS (`~clk`) in parallel to form a **transmission gate**.
When `clk = 1`, both switches conduct together to pass `0 V` and $V_{\text{DD}}$ cleanly; when `clk = 0`, both turn OFF and isolate the wire.

Wiring one input transmission gate `T1` (`clk`) and one feedback transmission gate `T2` (`~clk`) around two CMOS inverters builds a **level-sensitive D latch**:
- **Transparent Phase (`clk = 1`)**: Input switch `T1` closes while feedback switch `T2` opens, so output `Q` tracks every wiggle on `D`.
- **Hold Phase (`clk = 0`)**: Input switch `T1` opens while feedback switch `T2` closes, locking `Q` inside the two-inverter CMOS loop.

Because a transparent latch passes `D` throughout `clk = 1`, wiring its output back through combinational gates creates an uncontrolled oscillation loop.
Chaining a negative-level **master** latch (`T1` conducts when `clk = 0`) into a positive-level **slave** latch (`T3` conducts when `clk = 1`) constructs a **rising-edge D flip-flop** (**DFF**):
- **While `clk = 0`**: Master `T1` tracks `D` onto internal node `Q_m`, while slave `T3` stays OFF and slave `T4` holds old `Q`.
- **On rising `clk` (`0 -> 1`)**: Master `T1` snaps OFF (locking `Q_m` via `T2`), while slave `T3` switches ON to publish `Q_m` onto `Q`.
- **While `clk = 1`**: Master `T1` remains OFF, shielding `Q` from any changes on `D` until the next rising edge (**`posedge clk`**).

Switch across `SR Latch`, `CMOS D Latch`, and `CMOS Master-Slave DFF` to trace every transistor, transmission gate, and feedback loop interactively:

<CmosLatchFlipFlopDiagram />

Step through the four clock phases in the timing comparison below to contrast a D latch's high-phase leakage against a flip-flop's strict edge isolation:

<LatchVsFlipFlopDiagram />

In SystemVerilog, rising-edge flip-flops live inside `always_ff @(posedge clk)` using **non-blocking assignment** (`<=`) rather than immediate `=`.
An `always_ff` block samples every right-hand expression at `posedge clk` first, then commits all left-hand flip-flops simultaneously after reads complete.
Suppose two flip-flops `q1` and `q2` start at `0` while `d = 1`:

```systemverilog
always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin       // Active-low async reset clears both flip-flops immediately
        q1 <= 1'b0;
        q2 <= 1'b0;
    end else if (en) begin  // Clock enable holds previous state when en == 0
        q1 <= d;            // Captures old d = 1
        q2 <= q1;           // Captures old q1 = 0 -> resulting (q1, q2) = (1, 0)
    end
end
```

Using `=` inside `always_ff` would overwrite `q1 = 1` first and collapse `q2` onto `1` in a single cycle.
Conversely, omitting an `else` branch or default inside `always_comb` forces synthesis to preserve the old output when the missing branch executes—literally synthesizing an unwanted **inferred latch** in silicon.

### Clock Period, Setup, and Hold Windows

Chaining `Launch FF1` through combinational logic into `Capture FF2` imposes two timing bounds around every rising clock edge of period $T_{\text{clk}}$ (20 ns at 50 MHz).
After `posedge clk`, `Launch FF1` begins changing after **contamination clock-to-Q delay** ($t_{\text{ccq}}$) and settles reliably by **propagation clock-to-Q delay** ($t_{\text{pcq}}$).
Combinational logic adds a fastest short-path **contamination delay** ($t_{\text{cd}}$) and a slowest critical-path **propagation delay** ($t_{\text{pd}}$) before reaching `D2`.

For `Capture FF2`'s master transmission gate to latch the right bit cleanly, `D2` must settle at least **setup time** ($t_{\text{setup}}$) before the next edge.
After the edge, `D2` must stay steady for **hold time** ($t_{\text{hold}}$) while master `T1` finishes turning OFF, even as new data from `Launch FF1` races along the fast path ($t_{\text{ccq}} + t_{\text{cd}}$):

$$T_{\text{clk}} \ge t_{\text{pcq}} + t_{\text{pd}} + t_{\text{setup}}, \qquad t_{\text{ccq}} + t_{\text{cd}} \ge t_{\text{hold}}$$

Using representative 50 MHz delays ($T_{\text{clk}} = 20.0\text{ ns}$, $t_{\text{pcq}} = 0.8\text{ ns}$, $t_{\text{pd}} = 12.5\text{ ns}$, $t_{\text{setup}} = 0.7\text{ ns}$) puts worst-case arrival at $13.3\text{ ns}$, leaving $+6.0\text{ ns}$ of **setup slack** ahead of $19.3\text{ ns}$.
With $t_{\text{ccq}} = 0.3\text{ ns}$, $t_{\text{cd}} = 1.2\text{ ns}$, and $t_{\text{hold}} = 0.6\text{ ns}$, the fastest path reaches `D2` at $1.5\text{ ns}$, clearing $0.6\text{ ns}$ by $+0.9\text{ ns}$.
Slowing $T_{\text{clk}}$ fixes setup violations, whereas $T_{\text{clk}}$ cancels out of the hold bound—making hold violations clock-frequency-independent.

Adjust $T_{\text{clk}}$, $t_{\text{pd}}$, and $t_{\text{cd}}$ or click the presets to see why slowing the clock rescues setup violations while hold failures persist at any clock rate:

<ClockTimingBudgetVisualizer />

### Finite-State Machines in Hardware

Pairing a flip-flop state register (`always_ff`) with combinational next-state and output logic (`always_comb`) creates a **Finite-State Machine** (**FSM**).
In a **Moore** FSM, outputs depend strictly on the current registered state, isolating outputs from combinational input glitches.
In a **Mealy** FSM, outputs may also depend directly on current inputs, reacting within the same clock cycle at the cost of a longer combinational path.

Follow how registered state feeds combinational next-state and Moore output logic across the three-state `IDLE -> RUN -> DONE` cycle:

```mermaid
flowchart TD
    IN(["start, done"]) --> NS["always_comb<br/>next_state"]
    NS --> FF["always_ff DFF<br/>state <= next_state"]
    FF -->|state| NS
    FF -->|state| OUTC["always_comb<br/>busy = (state == RUN)"]
    OUTC --> OUT(["Moore busy"])
```

In SystemVerilog, hardware FSMs separate sequential state storage from combinational transitions using a `typedef enum logic` state type:

```systemverilog
typedef enum logic [1:0] {IDLE, RUN, DONE} state_t;
state_t state, next_state;

always_ff @(posedge clk or negedge rst_n)
    state <= !rst_n ? IDLE : next_state;

always_comb begin
    next_state = state;             // Default holds state cleanly (zero inferred latches)
    busy       = (state == RUN);    // Moore output depends only on registered state
    case (state)
        IDLE: if (start) next_state = RUN;
        RUN:  if (done)  next_state = DONE;
        DONE:            next_state = IDLE;
        default:         next_state = IDLE;
    endcase
end
```

Separating `always_ff` (`<=`) from `always_comb` (`=`) maps directly onto edge-triggered flip-flops plus combinational gates.

**Takeaway**: Cross-coupled CMOS inverters and transmission gates build level-sensitive latches and edge-triggered flip-flops whose setup/hold bounds govern sequential SystemVerilog (`<=`) and Moore/Mealy FSMs.

## 3. Semiconductor Memory Architecture

Flip-flops require roughly 20–24 transistors per bit, making kilobyte memories prohibitively huge if built from edge-triggered registers.
Replacing transmission-gate clock stages with shared row and column access wires shrinks each stored bit down to six transistors inside **Static Random-Access Memory** (**SRAM**).

### The Six-Transistor CMOS SRAM Bitcell

A **6T SRAM bitcell** keeps Section 2's 4-transistor cross-coupled CMOS inverter core (`M1`/`M2` pMOS pull-ups and `M3`/`M4` nMOS pull-downs) holding complementary nodes `Q` and `~Q`.
Two nMOS access transistors (`M5` and `M6`), both gated by a shared row **Wordline** ($\text{WL}$), bridge `Q` and `~Q` to vertical complementary **Bitlines** ($\text{BL}$ and $\overline{\text{BL}}$):
- **Hold ($\text{WL} = 0$)**: Both access transistors stay OFF, isolating the cell so `M1`–`M4` preserve `Q` indefinitely with tiny leakage power.
- **Read ($\text{WL} = 1$)**: Peripheral circuits precharge both $\text{BL}$ and $\overline{\text{BL}}$ to $V_{\text{DD}}$ and release them; when $\text{WL}$ rises, whichever side stores `0` pulls its bitline slightly down while a fast differential **sense amplifier** detects the small voltage split.
- **Write ($\text{WL} = 1$)**: Strong peripheral write drivers force $\text{BL} = 0\text{ V}$ and $\overline{\text{BL}} = V_{\text{DD}}$ (to write `0`) or the reverse (to write `1`), overpowering the cell's weak pMOS pull-up (`M1` or `M2`) to flip the inverter loop.

To prevent a read from accidentally flipping the cell, nMOS pull-downs (`M3`/`M4`) must be wider (stronger) than access transistors (`M5`/`M6`), which in turn must overpower weak pMOS pull-ups (`M1`/`M2`) during writes.

Switch between `Hold`, `Read`, `Write 0`, and `Write 1` in the 6T SRAM cell schematic to trace active MOSFETs, Wordline gating, and Bitline currents:

<SramCellDiagram />

### Addressable Memory Arrays and Multi-Port Scaling

Tiling $2^k$ rows of $W$-bit words shares one $\text{WL}$ wire horizontally across every cell in a row and shares one $\text{BL}$/$\overline{\text{BL}}$ pair vertically down each column.
To address any row $0 \dots 2^k - 1$ using a $k$-bit binary pattern (for example, 2-bit `00`, `01`, `10`, `11` for rows `0..3`, or 4-bit `0000`–`1111` for 16 rows), a **$k$-to-$2^k$ row decoder** asserts exactly one Wordline ($\text{WL}[\text{addr}] = 1$) at a time.
At the bottom of the columns, shared sense amplifiers and write drivers serve the entire vertical array, amortizing their area across hundreds of rows.

Adding a second simultaneous read port to one 6T SRAM array forces every cell to carry extra Wordlines and extra Bitlines, ballooning cell area quadratically.
Instead, designers needing two simultaneous reads and one write (**2R1W**, such as a dual-operand processor register file) often duplicate two compact **1R1W** banks sharing a single write port.

Toggle between `Single-Port SRAM (1RW)` and `Duplicated 2R1W Register Bank` and step `addr[1:0]` to trace row decoding and parallel bank reads:

<MemoryArrayDiagram />

### Memory Tiers and SystemVerilog Array Synthesis

Understanding 6T cells versus 24T flip-flops explains why digital chips combine three complementary memory tiers:

| Storage Structure | Cell Circuit | Read Timing | Bulk Reset | Area Density & Best Role |
| :--- | :--- | :--- | :--- | :--- |
| **Flip-Flop Array** | ~20–24T Master-Slave DFFs | Combinational (`0` cycles) | Instant via `rst_n` | Lowest density; used for program counters, control registers, pipeline stages, tiny queues |
| **Small Combinational SRAM** | Compact 6T SRAM array (16–64 entries) | Combinational (`0` cycles) | None (software-init) | Medium density; ideal for 32×32 `2R1W` register banks |
| **Dense Synchronous SRAM** | Custom 6T SRAM macro with sense amps | Synchronous (`1` clock cycle) | None (boot-loaded) | Highest on-chip SRAM density; used for KB instruction/data RAM |

Off-chip memories trade even more latency for capacity: **Synchronous Dynamic RAM** (**SDRAM**) shrinks each bit to one capacitor and one transistor (`1T1C`, refreshed every 64 ms), while **Flash** stores charge inside floating gates to survive power-off.
We design controllers for both external memories in Part II.

In SystemVerilog, an addressable memory array declares an unpacked array `logic [WIDTH-1:0] mem [0:DEPTH-1]`.
Writing synchronously on `posedge clk` while reading asynchronously (`assign rdata = mem[raddr];`) builds a zero-cycle-read array (when bulk reset is omitted), whereas registering the read inside `always_ff` builds a one-cycle synchronous array:

```systemverilog
logic [31:0] mem [0:1023];      // 1,024 words x 32 bits (4 KB)
always_ff @(posedge clk) begin
    if (we) mem[waddr] <= wdata;
    rdata <= mem[raddr];        // Registered read matches dense synchronous 6T macros
end
```

Omitting a reset loop over all 1,024 words matches real SRAM arrays, which lack a global clear transistor inside every 6T cell.

**Takeaway**: Six-transistor CMOS SRAM bitcells share row decoders and bitline sense amplifiers to pack dense memory arrays, trading synchronous 1-cycle reads against combinational small-SRAM banks and resettable flip-flop registers.

## 4. Programmable FPGA Fabric and Compilation

Custom **Application-Specific Integrated Circuits** (**ASICs**) etch fixed metal masks for one permanent chip design.
Our Gowin GW2A **FPGA** instead combines Sections 1–3's exact primitives—6T SRAM cells, CMOS multiplexers, flip-flops, and dense SRAM macros—into a reprogrammable fabric configured at boot by a **bitstream**.

### Configuration SRAM and Lookup Tables

Rather than wiring fixed `AND`, `OR`, and `XOR` gates permanently, an FPGA implements arbitrary logic functions using **lookup tables** (**LUTs**).
On our Gowin GW2A device, each 4-input lookup table (**LUT4**) stores all 16 rows of a 4-variable truth table (`0000` through `1111`) inside 16 **configuration SRAM** cells.
Those 16 memory bits feed a 4-stage binary tree of 15 two-input multiplexers (`8 + 4 + 2 + 1 = 15`), built from Section 1's 2-to-1 MUX primitive.
Input `I0` halves 16 candidate SRAM cells down to 8, `I1` halves 8 to 4, `I2` halves 4 to 2, and `I3` selects final output `F`.

Because every 4-input function traverses the same four MUX stages, CMOS transistor differences flatten away:
- A 6T 2-input `AND` sets the four SRAM rows where `I1 = 1, I0 = 1` (`0011`, `0111`, `1011`, and `1111`) to `1`, filling one LUT4.
- A 12T 2-to-1 `MUX` writes `I2 ? I1 : I0` into the 16 SRAM cells, filling one LUT4.
- A 24T 3-input odd-parity `XOR` (`I2 ^ I1 ^ I0`) sets eight of the 16 SRAM bits to `1`, filling one LUT4.

Choosing $k = 4$ balances logic capacity against exponential multiplexer growth ($2^k$ SRAM cells and $2^k - 1$ MUXes: LUT4 uses 16 bits, `LUT6` jumps $4\times$ to 64, and `LUT8` jumps $16\times$ to 256).
When a circuit needs 5 to 8 inputs, neighboring LUT4s merge through dedicated intra-tile multiplexers (`MUX2_LUT5` through `MUX2_LUT8`) rather than enlarging every base cell.

Switch across `2-Input AND`, `2-Input XOR`, `2-to-1 MUX`, and `3-Input Odd Parity` and toggle `I3..I0` to trace one active 6T SRAM cell through all four MUX stages:

<FpgaLutVisualizer />

### Complete Configurable Logic Tile Anatomy

Zooming out from one LUT4 reveals the repeating tile arrayed across the chip, called a **Configurable Logic Tile** (Gowin's **Configurable Function Unit**, or **CFU**).
Each tile pairs a **Configurable Logic Unit** containing four **Configurable Logic Sections** (`CLS0` through `CLS3`) with an input crossbar tapping nearby routing tracks.
Sections `CLS0` through `CLS2` each pack **two** symmetric logic lanes (`LUT4_0` and `LUT4_1`), **two** 1-bit registers (`Reg0` and `Reg1`), **two** bypass multiplexers (`F0/Q0` and `F1/Q1`), an intra-slice `MUX2_LUT5`, and a paired 2-bit Arithmetic Logic Unit (ALU) carry chain.
Both registers share `CLK`, clock enable `CE`, and set/reset `SR`, operating either as rising-edge DFFs or level-sensitive D latches.
Section `CLS3` supplies two combinational LUT4s without registers or carry logic, giving each CFU **8 LUT4s and 6 flip-flops** plus a 6-bit carry chain (20,736 LUT4s and 15,552 flip-flops across 2,592 tiles on the GW2A-LV18).

Setting configuration SRAM bits turns the exact same tile hardware into three building-block families across five operating modes:
- **Dual Combinational or Registered Logic**: Independent `F0`/`F1` LUT4 outputs, registered `Q0`/`Q1` outputs through `Reg0`/`Reg1`, or merged 5–8 input functions (`MUX2_LUT5..8`).
- **Paired 2-Bit Carry Arithmetic**: Hardwired `Carry0`/`XOR0` and `Carry1`/`XOR1` chains passing `CIN` to `COUT` across `CLS0..CLS2`.
- **Distributed LUT-RAM (`16x4`)**: Grouping four LUT4 configuration SRAM banks in `CLS0–CLS1` builds a `RAM16SDP4` cell, synthesizing Section 3.3's combinational-read arrays (`assign rdata = mem[raddr];`).

Switch across all five modes in the complete tile schematic to trace both `LUT4_0`/`Reg0` and `LUT4_1`/`Reg1`, `CE`/`SR` controls, `MUX2_LUT5`, and the 2-bit carry pair:

<FpgaLogicTileDiagram />

### Programmable Interconnect and Switch Matrices

Logic tiles sit inside a grid of horizontal and vertical copper **routing tracks** spanning single-tile, 2-to-4-tile, and cross-chip distances.
At tile borders, a **Connection Box** (**CB**) taps tracks into tile inputs and drives `F0`/`Q0` and `F1`/`Q1` back out.
Where channels intersect, a **programmable switch matrix** (**SM**) connects track segments using **SRAM-controlled nMOS pass transistors**.

Applying Section 1's lumped $RC$ model reveals why routing delay dominates FPGA speed:
- **Series Switch Resistance ($R_{\text{sw}}$)**: An active pass transistor inserts channel resistance directly in series with the copper segment.
- **Parasitic Drain Capacitance ($C_{\text{sw}}$)**: Even OFF transistors attached to that track add drain capacitance onto the wire.

Crossing one switch-matrix hop adds roughly `0.3–0.6 ns` of $R_{\text{sw}} C_{\text{sw}}$ delay, whereas an intra-tile wire takes tens of picoseconds.
Chaining just a few distant hops therefore costs more time than evaluating a LUT4 itself, encouraging placement tools to cluster communicating logic tightly.

Select a routing preset or toggle individual SRAM control bits (`WE`, `NS`, `WN`, `WS`, `EN`, `ES`) to watch conducting nMOS channels route `West` while parasitic junction drains load the track:

<FpgaSwitchMatrixDiagram />

### Whole-Chip Floorplan and Compilation Flow

Implementing wide multipliers or large memories out of LUT4s and switch matrices would burn hundreds of tiles and tens of nanoseconds.
The GW2A-LV18 floorplan therefore embeds hardened custom-CMOS islands directly inside the programmable tile array:
- **2,592 Logic Tiles (CFUs)**: Supply 20,736 LUT4s and 15,552 flip-flops for flexible datapaths, control, and FSMs.
- **46 Hardened Block SRAM (BSRAM) Blocks**: Dedicated 18-Kbit 6T SRAM macros (103.5 KB total) synthesizing Section 3.3's registered-read (`always_ff`) arrays for instruction, data, and weight memories.
- **48 Hardened 18x18 Digital Signal Processing (DSP) Multipliers**: Custom-CMOS multiplier-accumulators computing fast products and neural dot products in one cycle.
- **4 Phase-Locked Loops (PLLs) and Global Clock Tree**: Dedicated low-skew metal spines delivering `clk` simultaneously to all 15,552 flip-flops without switch-matrix hops.
- **8 Perimeter I/O Banks**: Programmable 1.2 V to 3.3 V buffers and pad registers connecting core logic to circuit-board traces.

Custom silicon maximizes clock speed and density, whereas an FPGA trades switch-matrix delay and LUT overhead for instant bitstream reconfiguration:

| Hardware Dimension | Custom CMOS Silicon (ASIC) | Gowin GW2A FPGA Fabric |
| :--- | :--- | :--- |
| **Gate Implementation** | Fixed pMOS/nMOS transistor masks per gate | Uniform 16-bit SRAM LUT4s (four 2-to-1 MUX stages) |
| **Signal Interconnect** | Direct custom metal traces with zero switch resistance | Connection boxes and nMOS switch matrices (0.3–0.6 ns per hop) |
| **Memory and Multiply** | Custom SRAM macros and multiplier trees anywhere on die | Hardened BSRAM (103.5 KB) and 18x18 DSP columns plus LUT-RAM |
| **Clock Distribution** | Custom-tuned metal clock trees | Hardened PLLs feeding dedicated low-skew global clock spines |
| **Turnaround Cost** | Months and high mask cost; immutable after fabrication | Seconds to recompile an SRAM bitstream and test on real pins |

Toggle between `Inter-Tile Switch-Matrix Route` and `Intra-Tile Local Merge` on the chip floorplan to relate logic tiles, hardened columns, I/O banks, and switch matrices:

<FpgaFabricMatrixDiagram />

Before powering real hardware, our build toolchain compiles SystemVerilog through three automated stages into a bootable bitstream while **Verilator** compiles the same HDL into native C++ for fast cycle-accurate simulation:

```mermaid
flowchart TD
    SV["SystemVerilog HDL<br/>assign, always_comb, always_ff"]
    SYN["Yosys Synthesis<br/>LUT4, MUX2, Carry, DFF, BSRAM"]
    PNR["nextpnr Place and Route<br/>CFU Tiles + Switch Matrix"]
    BIT["SRAM Bitstream<br/>Program GW2A-LV18"]
    SV --> SYN --> PNR --> BIT
```

**Yosys** lowers boolean expressions, state registers, and memory arrays into Gowin primitives (LUT4, `MUX2_LUT5..8`, ALU carry cells, `DFF*`, `RAM16SDP4`, and BSRAM).
Next, **nextpnr** places every cell onto physical `(x, y)` coordinates and routes switch-matrix SRAM bits within the 20 ns (50 MHz) clock budget.

**Takeaway**: FPGAs assemble 6T configuration SRAM, 15-MUX LUT4s, dual-FF CFUs, nMOS switch matrices, and hardened BSRAM/DSP islands into one reprogrammable chip configured from SystemVerilog via Yosys and nextpnr.

## Key Ideas

Core silicon, timing, memory, and FPGA mental models established from first principles:

- **Complementary CMOS and lumped $RC$ limits**: Inverting nMOS/pMOS networks scale delay as $R_{\text{total}} \times C_{\text{total}} \propto k(k+1)$, favoring shallow gate trees synthesized from `assign` and default-initialized `always_comb` blocks.
- **Transistor-level sequential storage**: CMOS transmission gates turn a 4T cross-coupled inverter loop into a transparent D latch, and chaining negative-level master plus positive-level slave latches builds a rising-edge flip-flop (`always_ff`, `<=`).
- **Setup vs. hold asymmetry**: Slowing $T_{\text{clk}}$ cures setup violations ($T_{\text{clk}} \ge t_{\text{pcq}} + t_{\text{pd}} + t_{\text{setup}}$), whereas hold margin ($t_{\text{ccq}} + t_{\text{cd}} \ge t_{\text{hold}}$) is clock-independent and depends only on fast-path delay.
- **Clean FSM decomposition**: Separating registered state (`always_ff`, `<=`) from combinational next-state and output logic (`always_comb`, `=`) eliminates inferred latches and isolates Moore outputs from input glitches.
- **6T SRAM cells and array scaling**: Cross-coupled inverters plus wordline access nMOS devices share row decoders and differential bitlines to deliver high density, while `2R1W` register files duplicate `1R1W` banks to avoid cell bloat.
- **Complete Gowin CFU tiles and switch dominance**: Each GW2A CFU packs 8 LUT4s, 6 clock-enabled flip-flops (`Reg0`/`Reg1` across `CLS0..CLS2`), and a 6-bit carry chain, trading 0.3–0.6 ns switch-matrix $R_{\text{sw}} C_{\text{sw}}$ hops for seconds-fast bitstream reconfiguration alongside hardened BSRAM and DSP columns.

## Check Your Understanding

Verify your grasp of each hardware layer by answering these questions and checking the linked section:

1. Why does doubling CMOS gate fan-in from $k = 2$ to $k = 4$ more than triple switching delay under the lumped $RC$ model? ([Fan-In Scaling and Critical Paths](#fan-in-scaling-and-critical-paths))
2. Why does a single CMOS transmission-gate D latch leak input changes during `clk = 1`, and how does pairing a master and slave latch prevent that leakage? ([CMOS D Latches and Master-Slave Flip-Flops](#cmos-d-latches-and-master-slave-flip-flops))
3. Why can slowing the clock frequency repair a setup violation yet never fix a hold violation? ([Clock Period, Setup, and Hold Windows](#clock-period-setup-and-hold-windows))
4. During a 6T SRAM read vs. write, why must the access nMOS (`M5`/`M6`) be weaker than the cell pull-down (`M3`/`M4`) yet stronger than the cell pull-up (`M1`/`M2`)? ([The Six-Transistor CMOS SRAM Bitcell](#the-six-transistor-cmos-sram-bitcell))
5. Why does a dual-operand register file duplicate two `1R1W` LUT-RAM banks rather than adding a second read port directly inside one 6T SRAM array? ([Addressable Memory Arrays and Multi-Port Scaling](#addressable-memory-arrays-and-multi-port-scaling))
6. Why do switch-matrix hops dominate FPGA critical paths compared to LUT4 lookup delay, and how do hardened BSRAM and DSP columns mitigate that cost? ([Whole-Chip Floorplan and Compilation Flow](#whole-chip-floorplan-and-compilation-flow))
