# Appendix A: Gowin GW2A FPGA Platform and Synthesis

This reference documents the target silicon for `brain`—the Gowin GW2A-LV18PG256C8/I7 **Field-Programmable Gate Array** (FPGA)—and the SystemVerilog synthesis contracts enforced across Part I.
Instead of repeating general CMOS logic, latch, or flip-flop theory, it captures the concrete tile geometry, interconnect delays, hardened silicon resources, and open-source Yosys/nextpnr synthesis behavior that shape every RTL tradeoff in Apex.

::: tip Prerequisites & Canonical Reading
This appendix assumes familiarity with CMOS logic gates, multiplexers, D flip-flops, setup/hold timing, 6T SRAM arrays, and basic Verilog/SystemVerilog.
If you want a refresher on those foundations, see Harris & Harris, *Digital Design and Computer Architecture (RISC-V Edition)*, Ch. 1–4 and Ch. 5.5, plus the [Canonical Reading List](/reading-list).
For full silicon electrical specifications, consult the Gowin *GW2A Series of FPGA Products Data Sheet* (DS102) and *Arora Architecture User Guide* (UG285).
:::

## Configuration SRAM and LUT4 Primitives

Custom **Application-Specific Integrated Circuits** (ASICs) etch fixed metal masks for one permanent chip design.
Our Gowin GW2A FPGA instead packs programmable lookup tables, registers, carry chains, and hardened SRAM/DSP islands into a fabric configured at power-up by an SRAM **bitstream**.

Rather than instantiating dedicated `AND`, `OR`, or `XOR` transistor gates, the GW2A implements combinational logic using 4-input **lookup tables** (LUT4s).
Each LUT4 stores all 16 rows of a 4-variable truth table (`0000` through `1111`) inside 16 **configuration SRAM** cells feeding a 4-stage binary tree of 15 two-input multiplexers (`8 + 4 + 2 + 1 = 15`).
Input `I0` halves 16 candidate SRAM cells to 8, `I1` halves 8 to 4, `I2` halves 4 to 2, and `I3` selects final output `F`.

Because every 4-input function traverses the same four multiplexer stages, gate-level transistor differences flatten away inside the fabric:
- A 2-input `AND` sets the four SRAM rows where `I1 = 1, I0 = 1` (`0011`, `0111`, `1011`, `1111`) to `1`, occupying one LUT4.
- A 2-to-1 `MUX` writes `I2 ? I1 : I0` across the 16 SRAM cells, occupying one LUT4.
- A 3-input odd-parity `XOR` (`I2 ^ I1 ^ I0`) sets eight of the 16 SRAM bits to `1`, occupying one LUT4.

Choosing $k = 4$ balances logic density against exponential multiplexer area ($2^k$ SRAM cells and $2^k - 1$ multiplexers: LUT4 uses 16 bits, `LUT6` jumps $4\times$ to 64, and `LUT8` jumps $16\times$ to 256).
When a function needs 5 to 8 inputs, neighboring LUT4s merge through dedicated intra-tile multiplexers (`MUX2_LUT5` through `MUX2_LUT8`) rather than enlarging every base cell.

Switch across `2-Input AND`, `2-Input XOR`, `2-to-1 MUX`, and `3-Input Odd Parity` and toggle `I3..I0` to trace one active configuration SRAM cell through all four multiplexer stages:

<FpgaLutVisualizer />

## Configurable Logic Tile Anatomy

Zooming out from one LUT4 reveals the repeating tile arrayed across the die, called a **Configurable Function Unit** (**CFU**).
Each CFU pairs four **Configurable Logic Sections** (`CLS0` through `CLS3`) with an input crossbar tapping adjacent routing tracks.
Sections `CLS0` through `CLS2` each contain **two** symmetric logic lanes (`LUT4_0` and `LUT4_1`), **two** 1-bit registers (`Reg0` and `Reg1`), **two** bypass multiplexers (`F0/Q0` and `F1/Q1`), an intra-slice `MUX2_LUT5`, and a hardwired 2-bit ALU carry/XOR spine.
Both registers share `CLK`, clock enable `CE`, and set/reset `SR`, operating either as rising-edge D flip-flops or level-sensitive D latches.
Section `CLS3` provides two combinational LUT4s without registers or carry logic, giving each CFU **8 LUT4s, 6 flip-flops, and a 6-bit carry chain** (20,736 LUT4s and 15,552 flip-flops across 2,592 CFUs on the GW2A-LV18).

Bitstream configuration turns that identical tile hardware into three building-block families across five modes:
- **Dual Combinational or Registered Logic**: Independent `F0`/`F1` LUT4 outputs, registered `Q0`/`Q1` outputs through `Reg0`/`Reg1`, or merged 5-to-8-input functions (`MUX2_LUT5..8`).
- **Paired 2-Bit Carry Arithmetic**: Hardwired `Carry0`/`XOR0` and `Carry1`/`XOR1` spines forwarding `CIN` to `COUT` across `CLS0`–`CLS2` with zero switch-matrix hops between adjacent bits (used by `alu.sv` in [Chapter 2](../chapters/02_arithmetic_datapath_and_register_file.md)).
- **Distributed LUT-RAM (`16x4`)**: Repurposing four LUT4 configuration SRAM banks inside `CLS0`–`CLS1` builds a `RAM16SDP4` (`1W1R`, 16-deep × 4-bit) memory cell with asynchronous combinational reads and no global bulk reset pin (used by `regfile.sv` in [Chapter 2](../chapters/02_arithmetic_datapath_and_register_file.md)).

Switch across all five modes in the tile schematic to trace `LUT4_0`/`Reg0`, `LUT4_1`/`Reg1`, `CE`/`SR` controls, `MUX2_LUT5`, and the 2-bit carry pair:

<FpgaLogicTileDiagram />

## Programmable Interconnect and Switch Matrices

CFU tiles sit inside a grid of horizontal and vertical copper **routing tracks** spanning single-tile, 2-to-4-tile, and cross-chip distances.
At each tile border, a **Connection Box** taps routing tracks into tile inputs and drives `F0`/`Q0` and `F1`/`Q1` back onto the grid.
Where horizontal and vertical channels intersect, a **programmable switch matrix** joins track segments through **SRAM-controlled nMOS pass transistors**.

Two parasitic terms explain why routing delay dominates FPGA timing closure far more than gate logic depth:
- **Series Switch Resistance ($R_{\text{sw}}$)**: Every active nMOS pass transistor inserts channel resistance directly in series with the copper track.
- **Parasitic Drain Capacitance ($C_{\text{sw}}$)**: Even OFF transistors attached to the same intersection load the wire with drain junction capacitance.

Crossing a single switch-matrix hop adds roughly 0.3–0.6 ns of $R_{\text{sw}} C_{\text{sw}}$ delay, whereas an intra-tile carry or `MUX2_LUT5` wire takes tens of picoseconds.
As a result, a carry-lookahead tree that routes through programmable switch matrices runs slower on the GW2A than a linear ripple chain riding the dedicated `CLS0`–`CLS2` carry spine.

Select a routing preset or toggle individual SRAM control bits (`WE`, `NS`, `WN`, `WS`, `EN`, `ES`) to watch conducting nMOS channels route `West` while parasitic junction drains load the track:

<FpgaSwitchMatrixDiagram />

## Whole-Chip Floorplan and Compilation Flow

Building wide multipliers or kilobyte memories out of LUT4s and switch matrices would consume hundreds of CFUs and tens of nanoseconds.
The GW2A-LV18 floorplan therefore embeds hardened custom-CMOS columns directly inside the programmable tile array:

| Hardened Resource | GW2A-LV18 Capacity | Apex `brain` Role |
| :--- | :--- | :--- |
| **Logic Tiles (CFUs)** | 2,592 tiles (20,736 LUT4s, 15,552 DFFs) | Datapath, control FSMs, `RAM16SDP4` register file, UART/SPI/CAN controllers |
| **Block SRAM (BSRAM)** | 46 × 18-Kbit macros (103.5 KB total) | 16 KB Boot ROM + 64 KB single-cycle on-chip BRAM (including 47.0 KB neural weights) |
| **DSP Multipliers** | 48 × `18x18` hardwired MAC blocks | RV32M multiply and dual-lane Q15 `Xapex` `mac` dot-product datapath |
| **Clocking (PLLs)** | 4 PLLs + dedicated low-skew clock tree | 50–100 MHz core clock and phase-shifted SDRAM clock distribution |
| **Perimeter I/O Banks** | 8 banks (1.2 V to 3.3 V) | QSPI Flash, 32 MB SDRAM, IMU SPI, dual CAN-FD transceivers, UART, stereo sync |

Comparing an ASIC against the GW2A highlights the tradeoffs that govern our RTL style across Parts I and II:

| Hardware Dimension | Custom CMOS Silicon (ASIC) | Gowin GW2A FPGA Fabric |
| :--- | :--- | :--- |
| **Gate Implementation** | Fixed pMOS/nMOS transistor masks per gate | Uniform 16-bit SRAM LUT4s (four 2-to-1 MUX stages) |
| **Signal Interconnect** | Direct custom metal traces with zero switch resistance | Connection boxes and nMOS switch matrices (0.3–0.6 ns per hop) |
| **Memory and Multiply** | Custom SRAM macros and multiplier trees anywhere on die | Hardened BSRAM (103.5 KB) and `18x18` DSP columns plus LUT-RAM |
| **Clock Distribution** | Custom-tuned metal clock trees | Hardened PLLs feeding dedicated low-skew global clock spines |
| **Turnaround Cost** | Months and high mask cost; immutable after fabrication | Seconds to recompile an SRAM bitstream and test on real pins |

Toggle between `Inter-Tile Switch-Matrix Route` and `Intra-Tile Local Merge` on the chip floorplan to relate logic tiles, hardened columns, I/O banks, and switch matrices:

<FpgaFabricMatrixDiagram />

Every SystemVerilog module in `systems/brain/rtl/` passes through two parallel open-source paths: **Verilator** compiles RTL into native C++ for cycle-accurate Cocotb/pytest simulation against `oracle.py`, while **Yosys** and **nextpnr-himbaechel** synthesize, place, and route the identical source into a bootable GW2A bitstream:

```mermaid
flowchart TD
    SV["SystemVerilog HDL<br/>assign, always_comb, always_ff"]
    SYN["Yosys Synthesis<br/>LUT4, MUX2, Carry, DFF, BSRAM"]
    PNR["nextpnr Place and Route<br/>CFU Tiles + Switch Matrix"]
    BIT["SRAM Bitstream<br/>Program GW2A-LV18"]
    SV --> SYN --> PNR --> BIT
```

Yosys lowers expressions, state registers, and memory arrays into Gowin primitives (`LUT4`, `MUX2_LUT5..8`, `ALU` carry cells, `DFF*`, `RAM16SDP4`, and `BSRAM`).
Next, `nextpnr` maps every primitive onto physical `(x, y)` tile coordinates and verifies static timing against our 20 ns (50 MHz) target clock period.

## SystemVerilog Synthesis Contracts for Gowin

Hardware description code looks superficially like software, but Yosys maps each construct strictly onto physical primitives inside the GW2A.
Four synthesis contracts recur throughout Part I:

1. **Combinational Blocks (`assign` and `always_comb`)**: Use blocking assignments (`=`) and assign a safe default to every output at the top of `always_comb` so no execution branch leaves an output unassigned.
   Omitting a branch forces Yosys to infer an unintended level-sensitive **D latch** (repurposing a CFU register as transparent storage), breaking static timing analysis and causing simulation-to-hardware mismatch.
2. **Sequential Registers (`always_ff`)**: Use non-blocking assignments (`<=`) inside `always_ff @(posedge clk)` so all flip-flops sample pre-edge values simultaneously and update in parallel without race conditions.
   Separate registered state updates (`always_ff`) from combinational next-state logic (`always_comb`) so Moore FSM outputs stay glitch-free on the global clock edge.
3. **Memory Array Inference (`FF` vs. `RAM16SDP4` vs. `BSRAM`)**: Unpacked arrays (`logic [W-1:0] mem [0:D-1]`) synthesize to completely different silicon depending on read timing, capacity, and reset style:

| SystemVerilog Pattern | Reset Loop? | Read Timing | Gowin Primitive Inferred | Used In Apex |
| :--- | :--- | :--- | :--- | :--- |
| Small array (`<= ~128–256` bits), async read | Optional | 0-cycle (`assign`) | CFU Flip-Flop array (`DFF*`) | `sync_fifo.sv` (16 × 8-bit UART queues, Ch. 3) |
| Medium array (`>= 512` bits), async read | **No bulk reset** | 0-cycle (`assign`) | Distributed LUT-RAM (`RAM16SDP4`) | `regfile.sv` (32 × 32-bit `2R1W` banks, Ch. 2) |
| Kilobyte array, registered read | **No bulk reset** | 1-cycle (`always_ff`) | Hardened Block SRAM (`BSRAM`) | Boot ROM & 64 KB on-chip BRAM (Ch. 4) |

Adding a `for` loop inside `if (!rst_n)` to clear every entry of a large unpacked array forces Yosys to abandon both `RAM16SDP4` and `BSRAM`—because real SRAM bitcells lack a global clear transistor—and explodes the array into thousands of individual CFU flip-flops:

```systemverilog
logic [31:0] mem [0:1023];      // 1,024 words x 32 bits (4 KB)
always_ff @(posedge clk) begin
    if (we) mem[waddr] <= wdata;
    rdata <= mem[raddr];        // Registered read maps cleanly onto hardened BSRAM
end
```

4. **Synthesis Gate Verification**: Every RTL step in `roadmap.yaml` runs `yosys -p "read_verilog -sv ...; synth_gowin -top <mod>; check -assert"` alongside Verilator simulation, failing immediately if a combinational loop, inferred latch, or unexpected cell explosion sneaks into the netlist.
