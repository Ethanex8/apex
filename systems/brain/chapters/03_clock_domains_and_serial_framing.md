# Chapter 3 Clock Domains and Serial Framing
<!-- chapter-template: v1 -->

Every robot brain executes inside a periodic digital clock while pushbuttons, serial cables, motor-bus transceivers, and camera shutters change voltage asynchronously.
Whenever an external transition hits a flip-flop's sampling aperture, the circuit faces metastability—and recovering asynchronous serial bytes over one wire adds clock-drift, noise-glitch, and queue-overrun hazards.

::: tip Prerequisites & Canonical Reading
This chapter assumes familiarity with D flip-flops, setup/hold timing constraints, and finite-state machines.
For a refresher on synchronous timing and clock-domain crossings, see Harris & Harris, *Digital Design and Computer Architecture (RISC-V Edition)*, Ch. 3.5, Clifford Cummings, *Clock Domain Crossing (CDC) Design & Verification Techniques Using SystemVerilog*, and the [Canonical Reading List](/reading-list).
For Gowin GW2A `DFFE` vs. `RAM16SDP4` synthesis thresholds and FSM contracts, see [Appendix A](../reference/gw2a_fpga_platform.md).
:::

We begin with setup/hold margins and metastability physics, build a reusable **Clock-Domain Crossing** (**CDC**) synchronizer and reset bridge, add fractional 16x serial framing and circular FIFOs, and wrap the peripheral for standalone 27 MHz FPGA echo bring-up.
Filter individual paths across the complete peripheral in the overview schematic before tracing each block:

<UartSystemOverviewDiagram />

## 1. Metastability and Asynchronous Inputs

Synchronous digital logic prevents capture ambiguity by holding every internal flip-flop input steady across its capture window $[T_{\text{clk}} - t_{\text{setup}},\, T_{\text{clk}} + t_{\text{hold}}]$.
Setup margin ($T_{\text{clk}} \ge t_{\text{pcq}} + t_{\text{pd}} + t_{\text{setup}}$) improves when you slow the clock period $T_{\text{clk}}$, whereas hold margin ($t_{\text{ccq}} + t_{\text{cd}} \ge t_{\text{hold}}$) is clock-independent and depends strictly on fast-path contamination delay.

Adjust $T_{\text{clk}}$, propagation delay $t_{\text{pd}}$, and contamination delay $t_{\text{cd}}$ (or pick a preset) to inspect the synchronous capture window that external asynchronous pins inevitably violate:

<ClockTimingBudgetVisualizer />

External wires share no clock with our FPGA, so an edge from a pushbutton or remote UART transmitter will eventually land squarely inside that forbidden aperture window $T_W$.

### What Happens Inside an Undecided Flip-Flop

When input `D` switches inside aperture $T_W$ around `posedge clk`, the flip-flop's cross-coupled CMOS feedback loop traps an illegal mid-rail voltage near its switching threshold $V_M$ instead of snapping cleanly to `0 V` or $V_{\text{DD}}$.
Physically, the cross-coupled inverters behave like a ball balanced atop a symmetric hill where opposing currents cancel (**metastability**).
Tiny thermal noise soon nudges the voltage off center by initial offset $v_0 \ne 0$, and positive feedback then amplifies that offset exponentially to a valid logic rail.

Let $v(t)$ measure voltage deviation from $V_M$ up to logic **decision threshold** $V_{\text{th}}$.
Around $V_M$, linear positive feedback gives $\frac{d|v|}{dt} = \frac{|v|}{\tau}$ for $0 < |v| \le V_{\text{th}}$, where **regeneration time constant** $\tau$ characterizes transistor gain bandwidth.
Separating variables and integrating from $|v(0)| = |v_0| > 0$ up to $V_{\text{th}}$ yields the **escape time** $t_{\text{esc}}$:

$$
\begin{aligned}
\int_{|v_0|}^{V_{\text{th}}} \frac{du}{u} &= \int_0^{t_{\text{esc}}} \frac{dt}{\tau} \\
t_{\text{esc}} &= \tau \ln\!\left(\frac{V_{\text{th}}}{|v_0|}\right).
\end{aligned}
$$

Halving $|v_0|$ adds a fixed $\tau \ln 2$ delay, yet no finite upper bound caps $t_{\text{esc}}$ because $|v_0|$ can land arbitrarily close to zero.

Select an initial offset regime in the bistable hill diagram to see how $|v_0|$ dictates escape speed and adds $\tau \ln 2$ per halving:

<MetastableHillDiagram />

Downstream logic fails whenever the latch stays unresolved past the circuit's **resolution margin** $t_{\text{res}}$ ($t_{\text{esc}} > t_{\text{res}}$) before the next clock edge.

### Quantifying Mean Time Between Failures

Asynchronous edges arrive at random phases relative to local clock $f_{\text{clk}}$.
We measure synchronizer reliability via **Mean Time Between Failures** ($\text{MTBF}$), the average operating time between unresolved capture events.
Each asynchronous transition at rate $f_{\text{data}}$ hits aperture $T_W$ with probability $f_{\text{clk}} T_W = T_W / T_{\text{clk}}$ ($T_W \le T_{\text{clk}}$), entering metastability at rate $f_{\text{clk}} f_{\text{data}} T_W$.

Assuming trapped offset $v_0$ is uniformly distributed across $[-V_{\text{th}},\, V_{\text{th}}]$, the latch stays unresolved past $t_{\text{res}}$ precisely when $|v_0| < V_{\text{th}}\, e^{-t_{\text{res}} / \tau}$—fraction $e^{-t_{\text{res}} / \tau}$ of metastable entries.
Multiplying entry rate by failure fraction gives the unresolved failure rate, whose reciprocal is $\text{MTBF}$:

$$
\begin{aligned}
\text{Failure Rate} &= f_{\text{clk}} f_{\text{data}} T_W \, e^{-t_{\text{res}} / \tau} \\
\text{MTBF} &= \frac{e^{t_{\text{res}} / \tau}}{f_{\text{clk}} f_{\text{data}} T_W}.
\end{aligned}
$$

Because $t_{\text{res}}$ sits inside the exponent, even a modest slack gain transforms an unsafe design into one that outlasts the silicon by orders of magnitude.
On our 50 MHz FPGA ($T_{\text{clk}} = 20\text{ ns}$) sampling a 1 MHz asynchronous pin with $\tau = 0.25\text{ ns}$ and $T_W = 0.08\text{ ns}$, $f_{\text{clk}} f_{\text{data}} T_W = 4{,}000\text{ s}^{-1}$.
Leaving a single capturing flip-flop driving combinational logic only $t_{\text{res}} = 4.0\text{ ns}$ of slack ($e^{16}$) yields $\text{MTBF} = e^{16} / 4{,}000 \approx 2{,}222\text{ s}$ (about 37 minutes).
Dedicating one direct flip-flop-to-flip-flop stage with zero combinational gates raises resolution margin to $t_{\text{res}} = 18.5\text{ ns}$ ($e^{74} \approx 1.37 \times 10^{32}$), boosting $\text{MTBF}$ past $10^{21}$ years.

Adjust the clock frequency, input toggle rate, resolution margin, and stage count to compare single-stage vs. two-stage reliability visually:

<MetastabilityExplorer />

**Takeaway**: External pins inevitably violate synchronous capture windows, and dedicating nearly one full clock period of resolution margin $t_{\text{res}}$ inside $\text{MTBF} \propto e^{t_{\text{res}}/\tau}$ turns 37-minute failures into geological timescales.

## 2. Two-Stage Synchronizers and Clean Reset Bridges

Maximizing $t_{\text{res}}$ isolates the first capturing flip-flop behind a second flip-flop connected only by short direct metal.
One parameterized module handles both external serial data lines and glitch-free hardware reset release.

### The Two-Flip-Flop Data Synchronizer

Inside [`cdc_sync`](../rtl/periph/cdc_sync.sv), parameter `STAGES` defaults to `2` flip-flops and `RESET_VAL` sets the async-reset level (`1'b1` for active-high-idle pins such as `rx_pin`, or `1'b0` to filter pushbutton `ext_rst_n` into system reset `sync_rst_n`).
Ports `clk`, active-low `rst_n`, raw `d_async`, and synchronized `q_sync` isolate Stage 0 (`sync_pipe[0]`) from Stage 1 (`sync_pipe[STAGES-1]`).

Switch between Data Sync, Reset Bridge, and Multi-Bit Bus Hazard to inspect the active-low preset (`PRE_N`) and clear (`CLR_N`) wiring and why parallel lanes corrupt counters:

<SynchronizerTopologyDiagram />

<!-- book-sync: cdc_sync['lint_off SYNCASYNCNET'..'assign q_sync'] -->
<<< @/systems/brain/rtl/periph/cdc_sync.sv#L49-L63

Two hardware details keep [`cdc_sync`](../rtl/periph/cdc_sync.sv) reliable through synthesis and place-and-route:
- **Zero inter-stage combinational logic**: Omitting gates between `sync_pipe[0]` and `sync_pipe[1]` leaves $T_{\text{clk}} - t_{\text{pcq}} - t_{\text{setup}} - t_{\text{route}}$ for metastability resolution, where $t_{\text{route}}$ is inter-stage wire delay.
- **Synthesis and CDC attributes**: Marking `sync_pipe` with `(* async_reg = "true", keep = "true" *)` stops Yosys from pruning or merging stages and tags the chain so place-and-route tools favor adjacent placement.

This two-stage pattern works strictly for **single-bit** signals (or slow handshakes) changing infrequently relative to `clk`.
Synchronizing a raw multi-bit counter bit by bit fails because independent wire skew lets some bits resolve in cycle $k$ while neighboring bits resolve in cycle $k + 1$, fabricating a bogus intermediate value.

### Asynchronous Assert and Synchronous Reset Release

A mechanical reset button or power supervisor drops active-low `rst_n` asynchronously even if the clock has stopped, so **reset assertion** must remain asynchronous (`negedge rst_n`).
Releasing `rst_n` back to `1`, however, creates a **reset recovery** hazard identical to setup violations on `D`.
If raw external reset rises next to `posedge clk`, routing skew lets half an FSM wake up in cycle $k$ while the other half stays frozen until cycle $k + 1$, launching the circuit into an illegal state.

Instantiating [`cdc_sync`](../rtl/periph/cdc_sync.sv) with `.rst_n(ext_rst_n)`, `.d_async(1'b1)`, `RESET_VAL = 1'b0`, and `.q_sync(sync_rst_n)` solves both halves simultaneously:
1. When `ext_rst_n` drops to `0`, `negedge rst_n` clears both stages immediately (zero cycles), halting all downstream logic safely.
2. When `ext_rst_n` returns to `1`, `1'b1` shifts through Stage 0 and Stage 1 so `sync_rst_n` rises synchronously for every downstream flip-flop on the exact same clock edge.

Switch between the bridged and unbridged waveforms and move the external release edge to inspect how the reset bridge eliminates recovery skew:

<ResetBridgeTimingDiagram />

Because `sync_rst_n` drives downstream `always_ff @(posedge clk or negedge sync_rst_n)` blocks, [`cdc_sync.sv`](../rtl/periph/cdc_sync.sv) carries a targeted local waiver for Verilator's `SYNCASYNCNET` warning.

**Takeaway**: One `cdc_sync` shift chain protects single-bit asynchronous inputs (`RESET_VAL = 1'b1`) and builds a glitch-free async-assert, sync-deassert reset bridge (`d_async = 1'b1`, `RESET_VAL = 1'b0`).

## 3. Serial Framing and Fractional Oversampling

Once `rx_pin` enters the local clock domain via `cdc_sync` as `rx_sync`, we recover asynchronous serial bytes without a shared clock wire across both the 115,200-baud debug console (`UART0`) and the 2 Mbps vision bridge (`UART1`).

### The 8N1 Serial Frame Contract

An idle line rests at logic `1` so disconnected cables stay quiet, and each 8N1 frame (8 data bits, no parity, 1 stop bit) spans ten nominal bit slots of duration $T_{\text{bit}} = 1 / f_{\text{baud}}$:

| Frame Slot | Wire Level | Duration | Receiver Action |
| :--- | :---: | :---: | :--- |
| **Idle** | `1` | $\ge 0$ | Wait for falling `1 -> 0` start edge |
| **Start Bit** | `0` | $1\,T_{\text{bit}}$ | Start bit timer; validate `0` at midpoint ($0.5\,T_{\text{bit}}$) |
| **Data `D0`..`D7`** | `byte[0]`..`byte[7]` | $8\,T_{\text{bit}}$ | Sample each bit LSB-first at $1.5,\, 2.5,\, \dots,\, 8.5\,T_{\text{bit}}$ |
| **Stop Bit** | `1` | $1\,T_{\text{bit}}$ | Verify `1` at $9.5\,T_{\text{bit}}$; push byte or flag framing error |

Sending least-significant bit `D0` first lets the receiver shift incoming bits rightward into `{rx_sync, rx_shift[7:1]}` so `D0` lands in Bit 0 after eight shifts.

Select a preset or toggle individual bits to inspect the exact 8N1 wire waveform for `'A'` (`0x41`) and other byte patterns:

<UartFrameExplorer />

### Why 16x Oversampling and Clock-Drift Bounds Matter

Sampling once per nominal bit period fails against both brief noise dips (false starts) and cumulative oscillator mismatch $\delta = (f_{\text{tx}} - f_{\text{rx}}) / f_{\text{rx}}$ across ten consecutive bits.
Dividing each bit into 16 sub-intervals (**16x oversampling**) fixes both:
- **Start-edge glitch rejection**: After seeing `rx_sync = 0`, the receiver counts 8 ticks to index `7` ($0.5\,T_{\text{bit}}$) and aborts back to idle if the line returned to `1`.
- **Center-bit alignment**: Advancing 16 ticks between subsequent samples hits $1.5, 2.5, \dots, 9.5\,T_{\text{bit}}$ at each bit center.

Counting $(k + 0.5)$ local receiver bit periods ($T_{\text{rx}} = 1 / f_{\text{rx}}$) against transmitter period $T_{\text{bit}} = 1 / f_{\text{tx}}$ shifts sample $k$ by $+(k + 0.5)\,\delta\,T_{\text{bit}}$, alongside up to $\pm \frac{1}{16}\,T_{\text{bit}}$ of initial start-edge quantization.
Keeping the Stop-bit sample at $9.5\,T_{\text{bit}}$ strictly inside open window $(9.0,\, 10.0)\,T_{\text{bit}}$ bounds tolerated oscillator mismatch:

$$
\begin{aligned}
9.5\,|\delta| + \frac{1}{16} &< \frac{1}{2} \\
|\delta| &< \frac{7}{152} \approx 4.61\%.
\end{aligned}
$$

Sweep remote clock drift in the eye diagram to observe how sample instants and the $\pm\frac{1}{16}\,T_{\text{bit}}$ quantization band shift inside $\pm 4.61\%$:

<OversamplingDriftVisualizer />

Quartz crystals drift under $\pm 0.01\%$ ($\pm 100$ ppm), giving >400× margin while still surviving $\pm 3.5\%$ uncalibrated clocks.
Crucially, the receiver must return to idle immediately after sampling Stop at $9.5\,T_{\text{rx}}$: at $+3.5\%$ remote drift, waiting until $10.0\,T_{\text{rx}}$ reaches $10.35\,T_{\text{bit}}$ and misses a back-to-back Start edge at $10.0\,T_{\text{bit}}$ ($10 / 1.035 \approx 9.66\,T_{\text{rx}}$).

### Exact Fractional Bresenham Oversampling

[Appendix B](../reference/rv32_reference.md#clint-and-uart0-register-map) (introduced in [Chapter 1](01_isa_and_binary_arithmetic.md#lock-free-64-bit-timer-reads-and-glitch-free-alarms)) defines `UartReg.BAUDDIV` as the integer clock count per serial bit.
That equals `434` at 50 MHz / 115,200 baud, `234` at 27 MHz / 115,200 baud (`-0.16%` bit-period rounding vs. nominal), and `25` at 50 MHz / 2 Mbps.
Generating the 16x sample tick via naive integer division (`bauddiv // 16`) adds severe sub-bit truncation error on top of integer `BAUDDIV` across two of Apex's three real clock/baud targets:

| Configuration (`CLK_HZ` / Baud) | Integer `BAUDDIV` | Naive `BAUDDIV // 16` | Naive Sub-Bit Error | Bresenham Sub-Bit Error |
| :--- | :---: | :---: | :---: | :---: |
| 50 MHz / 115,200 | `434` | `27` ($16 \times 27 = 432$) | $-0.46\%$ | $0.00\%$ (434 clocks) |
| 27 MHz / 115,200 | `234` | `14` ($16 \times 14 = 224$) | $-4.27\%$ | $0.00\%$ (234 clocks) |
| 50 MHz / 2,000,000 | `25` | `1` ($16 \times 1 = 16$) | $-36.00\%$ | $0.00\%$ (25 clocks) |

At 2 Mbps (`BAUDDIV = 25`), `25 // 16 = 1` shortens every bit period by 36% (running 56.25% too fast), corrupting every frame.
Even on the 27 MHz Tang Primer 20K dock at 115,200 baud, sub-bit truncation consumes 4.27% of our 4.61% drift budget (whereas integer rounding `234` vs. `234.375` costs just 0.16%).

Instead, we adapt Bresenham's integer accumulator to emit exactly 16 evenly distributed ticks across any effective divisor $D = \max(16,\, \text{bauddiv}) \ge 16$.
Starting from $a_0 = 0$, each clock adds $+16$ modulo $D$ and fires tick $q_k = \mathbf{1}[a_k + 16 \ge D]$:

$$
\begin{aligned}
q_k &= \mathbf{1}[a_k + 16 \ge D], \qquad a_{k+1} = a_k + 16 - q_k D \\
\sum_{k=0}^{D-1} q_k &= \frac{a_0 - a_D + 16D}{D} = 16 \quad \text{whenever } a_D = a_0.
\end{aligned}
$$

Because $16D$ divides cleanly by $D$, $a_D$ returns identically to $a_0 = 0$ after every $D$ cycles—delivering **0.00% cumulative sub-bit error** with per-tick jitter under 1 system clock (e.g., at $D = 25$, $0 \xrightarrow{0} 16 \xrightarrow{1} 7 \xrightarrow{0} 23 \xrightarrow{1} 14 \dots \to a_{25} = 0$).
Inside [`rx_bresenham_tick`](../rtl/periph/uart_rx.sv#L65-L70), subtracting `MIN_OS_DIV` (`16`) from `eff_bauddiv` avoids 32-bit unsigned overflow without widening to a 33-bit adder:

<!-- book-sync: rx_bresenham_tick -->
<<< @/systems/brain/rtl/periph/uart_rx.sv#L65-L70

**Takeaway**: 16x oversampling rejects half-bit glitches and tolerates $\pm 4.61\%$ drift, while a Bresenham accumulator eliminates the 4.27%–36% integer-division errors across 27 MHz and 2 Mbps targets.

## 4. Circular Byte Queues and Serial Controller

Because a 50 MHz CPU executes 4,340 clock cycles during one 115,200-baud byte, polling single bytes stalls bursts and risks dropping incoming traffic.
Adding 16-byte TX and RX **First-In, First-Out** (FIFO) queues decouples processor bus accesses from slow serial wire timing.

### Circular FIFO Pointers, Same-Cycle Handoff, and Synthesis

[`sync_fifo.sv`](../rtl/periph/sync_fifo.sv) pairs a 16-entry byte array (`mem`) with 4-bit wraparound pointers `wr_ptr` and `rd_ptr` plus a 5-bit occupancy counter `count` (`0..16`).
Tracking explicit `count` eliminates the classic circular-buffer ambiguity where `wr_ptr == rd_ptr` holds for both empty (`0`) and full (`16`).

Step through `Push`, `Pop`, `Fill`, and `Simultaneous Push + Pop` to observe how `wr_ptr`, `rd_ptr`, and `count` update without colliding:

<CircularFifoVisualizer />

Consider the boundary case in [`fifo_ctrl`](../rtl/periph/sync_fifo.sv#L79-L102) when the RX FIFO is full (`count == 16`) and firmware (or the echo FSM) reads `RXDATA` (`pop_valid = 1`) on the exact edge a new byte finishes (`push_valid = 1`).
Setting `ALLOW_FULL_PUSH_ON_POP = 1'b1` on `u_rx_fifo` in [`uart.sv`](../rtl/periph/uart.sv) enables `push_en = push_valid && (!full || (ALLOW_FULL_PUSH_ON_POP && pop_en))`, completing both transfers on that edge without pulsing `rx_overrun` (`push_drop`) and leaving `count` unchanged:

<!-- book-sync: fifo_ctrl -->
<<< @/systems/brain/rtl/periph/sync_fifo.sv#L79-L102

Just like [Chapter 2](02_arithmetic_datapath_and_register_file.md#omitting-bulk-reset-to-target-duplicated-lut-ram)'s `regfile.sv`, `mem` inside `sync_fifo.sv` omits a bulk reset loop (resetting only `wr_ptr`, `rd_ptr`, and `count`).
Whereas Chapter 2's 1,024-bit register file crossed Gowin's LUT-RAM threshold into `RAM16SDP4`, each 128-bit (`16 x 8`) FIFO sits below that threshold ([Appendix A](../reference/gw2a_fpga_platform.md#systemverilog-synthesis-contracts-for-gowin)), so Yosys maps both `mem` arrays onto compact `DFFE` flip-flop banks.

### Full-Duplex TX/RX State Machines and MMIO Contract

Independent [`uart_tx`](../rtl/periph/uart_tx.sv) and [`uart_rx`](../rtl/periph/uart_rx.sv) finite-state machines (`typedef enum logic` state registers with glitch-free registered outputs) run concurrently inside [`uart`](../rtl/periph/uart.sv):
- **Transmitter (`TX_IDLE`, `TX_START`, `TX_DATA`, `TX_STOP`)**: Pops `tx_head` when `!tx_empty`, drives registered `tx_pin`, shifts `D0..D7` LSB-first every `eff_bauddiv` clocks, and holds Stop (`1'b1`).
- **Receiver (`RX_IDLE`, `RX_START`, `RX_DATA`, `RX_STOP`, `RX_WAIT_IDLE`)**: Triggers on `!rx_sync`, validates Start at tick `7`, shifts 8 data bits every 16 ticks, and flags Stop errors.

Holding in `RX_WAIT_IDLE` until `rx_sync` returns high stops a held-low cable break from fabricating continuous garbage bytes.

Switch between the RX and TX engines and click any state pill to inspect its transition guards interactively:

<UartFsmDiagram />

The zero-wait bus interface implements the register map in [`oracle.py`](../sim/oracle.py) and [Appendix B](../reference/rv32_reference.md#clint-and-uart0-register-map):

| Offset | Register | Read Behavior | Write Behavior | Reset Default |
| :---: | :--- | :--- | :--- | :--- |
| `0x0` | `TXDATA` | Returns `32'd0` | Pushes `bus_wdata[7:0]` if `!tx_full` (drops silently if full) | Empty |
| `0x4` | `RXDATA` | Returns `rx_head` and pops RX FIFO (`32'd0`, no pop when `rx_empty`) | Ignored | Empty |
| `0x8` | `STATUS` | `Bit 2` `RX_VALID` (`~rx_empty`), `Bit 1` `TX_EMPTY` (`tx_empty && !tx_busy`), `Bit 0` `TX_READY` (`~tx_full`) | Ignored (read-only) | `32'h0000_0003` |
| `0xC` | `BAUDDIV` | Returns programmed `bauddiv_reg` | Stores `max(1, bus_wdata)` | `CLK_HZ / DEFAULT_BAUD` |

Unlike `oracle.py`'s instantaneous TX buffer, hardware `uart.sv` exposes live serialization backpressure through `TX_READY` and `TX_EMPTY`.
Writing `BAUDDIV = 0` clamps stored `bauddiv_reg` to `1` for exact `oracle.py` readback parity, while both FSMs share `eff_bauddiv = max(16, bauddiv_reg)` so sub-16 writes never underflow the 16x Bresenham divider.

**Takeaway**: Explicit occupancy counts enable overrun-free same-cycle push+pop, `RX_WAIT_IDLE` blocks line-break floods, and `BAUDDIV` clamping preserves `oracle.py` readback parity without divider underflow.

## 5. Standalone FPGA Wrapper and Simulation Verification

Before assembling the full RISC-V core, we wrap `cdc_sync` and `uart` in a standalone FPGA top-level circuit ready to echo characters on real 27 MHz silicon.

### The 27 MHz Tang Primer 20K Echo Wrapper

[`uart_echo_top`](../rtl/uart_echo_top.sv) sets `CLK_HZ = 27_000_000` (`DEFAULT_BAUDDIV = 234` at 115,200 baud) for the Sipeed Tang Primer 20K onboard crystal.
It filters pushbutton `rst_n_async` through a `cdc_sync` reset bridge and pairs combinational MMIO mux `echo_mmio_drive` with sequential FSM `echo_fsm_seq`:

<!-- book-sync: echo_fsm_seq['case (echo_state)'..'endcase'] -->
<<< @/systems/brain/rtl/uart_echo_top.sv#L135-L159

When `uart_bus_ready` is high and `STATUS` shows both `RX_VALID` (`Bit 2`) and `TX_READY` (`Bit 0`), `ECHO_READ` latches `RXDATA` into `echo_byte` while `echo_mmio_drive` issues a zero-wait `TXDATA` write on `ECHO_WRITE`.
Two status LEDs expose live hardware behavior: `led_tx_active = !tx_idle_status` lights during TX activity, and sticky `led_rx_err` latches `rx_frame_err || rx_overrun`.

### Cocotb Simulation and Gowin Synthesis Audit

[`Makefile`](../tb/Makefile) compiles all seven SystemVerilog RTL/TB files under Verilator (`-Wall`) and runs eight Cocotb tests in [`test_uart.py`](../tb/test_uart.py) across five verification areas:
1. **CDC and Reset Bridge**: Confirms immediate async reset assertion (`1 -> 0`, `0 -> 1`), exact 2-edge synchronous reset release, and 2-cycle `d_async -> q_sync` latency.
2. **Oracle MMIO Parity**: Checks reset defaults, unmapped-offset zero reads, read-only `STATUS`, `BAUDDIV = 0 -> 1` clamping (with 16-cycle floor TX/RX checks), and destructive `RXDATA` pops lockstep against [`Oracle`](../sim/oracle.py#L373-L819).
3. **115,200 and 2 Mbps Loopback**: Verifies LSB-first TX bit timing and RX recovery across `0x00`, `0x55`, `0xAA`, `0xFF`, and `'A'` (`0x41`).
4. **Clock Drift, Glitches, and Framing Errors**: Injects back-to-back zero-idle frames at $\pm 3.5\%$ remote drift, 120 ns sub-half-bit low glitches at 2 Mbps, and missing Stop bits:

<!-- book-sync: test_uart_clock_drift_and_glitch_rejection['for factor in'..'assert await watcher is True'] -->
<<< @/systems/brain/tb/test_uart.py#L285-L305

5. **FIFO Capacity, Same-Cycle Push+Pop, Mid-Flight Reset, Full Duplex, and Echo**: Verifies 16-byte limits, `rx_overrun`, simultaneous push+pop, mid-frame reset recovery, 2 Mbps full duplex, and 27 MHz `uart_echo_top` echo.

Running `yosys synth_gowin` with `check -assert` across `cdc_sync`, `uart`, and `uart_echo_top` verifies netlist integrity, while `stat` and Verilator `-Wall` confirm zero latches and native Gowin LUT4, MUX2, carry, and flip-flop (`DFFC`, `DFFCE`, `DFFE`, `DFFP`, `DFFPE`) mapping.

**Takeaway**: Wrapping `uart` in a 3-state MMIO echo loop validates the entire CDC, FIFO, Bresenham oversampler, and MMIO register contract in simulation and Gowin synthesis ahead of physical bench capture.

## Key Ideas

Core hardware invariants for clock-domain crossings and fractional serial framing:

- **Exponential metastability escape**: A flip-flop caught near $V_M$ diverges as $v(t) = v_0 e^{t/\tau}$, giving $\text{MTBF} = e^{t_{\text{res}}/\tau} / (f_{\text{clk}} f_{\text{data}} T_W)$.
- **Back-to-back 2-FF isolation**: Placing zero combinational logic between Stage 0 and Stage 1 inside `cdc_sync` maximizes $t_{\text{res}}$ for single-bit pins, while multi-bit buses require handshakes or FIFOs to prevent skew corruption.
- **Async assert, sync reset release**: Wiring `cdc_sync` with `d_async = 1'b1` and `RESET_VAL = 1'b0` halts logic immediately on `negedge rst_n` yet releases every flip-flop on one clean rising clock edge.
- **16x oversampling vs. drift**: Checking Start at midpoint tick `7` rejects half-bit glitches while 16-tick spacing tolerates $\pm 4.61\%$ oscillator mismatch across a 10-bit 8N1 frame.
- **Fractional Bresenham ticks**: Accumulating $+16 \pmod{\text{eff\_bauddiv}}$ emits exactly 16 ticks per bit period, eliminating the 4.27%–36% integer-truncation errors of `bauddiv // 16`.
- **Count-disambiguated circular FIFOs**: Tracking 5-bit `count` alongside 4-bit pointers separates empty (`0`) from full (`16`) and enables overrun-free simultaneous push+pop.

::: info Upcoming in Chapter 3
The second half of this chapter moves from Verilator simulation onto physical 3.3 V hardware by flashing the `uart_echo_top` bitstream onto the Tang Primer 20K FPGA dock.
We will then wire a 24 MHz USB logic analyzer safely without 5 V over-voltage and decode live 115,200-baud 8N1 serial frames on the bench.
:::
