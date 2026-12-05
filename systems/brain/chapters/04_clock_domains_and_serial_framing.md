# Chapter 4 Clock Domains and Serial Framing
<!-- chapter-template: v1 -->

Every robot brain lives inside a clean, periodic digital clock while the physical world around it ignores clock edges completely.
Pushbutton resets, serial cables, motor-bus transceivers, and camera shutters change voltage whenever fingers or remote oscillators choose.
Any external edge landing inside a flip-flop's setup or hold window creates an asynchronous capture hazard.

By the end of this chapter, you will be able to:
- Derive how an undecided flip-flop escapes its metastable midpoint exponentially and calculate system reliability with a two-stage synchronizer.
- Build an asynchronous-assert, synchronous-deassert reset bridge so every hardware state machine exits reset on the exact same clock edge.
- Design a fractional 16x-oversampled 8N1 serial receiver that rejects noise glitches and absorbs realistic clock drift without losing frames.
- Connect circular byte queues, a finite-state transmitter and receiver, and memory-mapped registers into a standalone hardware echo circuit.
- Verify the serialized logic in simulation and validate live 3.3 V waveforms on an FPGA development board with a logic analyzer.

We begin with the physics of an undecided flip-flop and build a reusable **Clock-Domain Crossing** (**CDC**) two-stage synchronizer and reset bridge.
We then add fractional 16x serial framing, circular byte queues, and a standalone FPGA wrapper.
Filter individual paths across the complete peripheral in the overview schematic before tracing each block from first principles:

<UartSystemOverviewDiagram />

## 1. Metastability and Asynchronous Inputs

[Chapter 1](01_digital_silicon_and_fpga_architecture.md#clock-period-setup-and-hold-windows) showed how synchronous logic guarantees clean capture by holding every internal wire steady across the capture window $[T_{\text{clk}} - t_{\text{setup}},\, T_{\text{clk}} + t_{\text{hold}}]$.
External wires obey no shared clock, so an edge from a pushbutton or remote transmitter can land squarely inside that forbidden window and trap a flip-flop between logic levels.

### What Happens Inside an Undecided Flip-Flop

Recall from [Chapter 1](01_digital_silicon_and_fpga_architecture.md#cmos-d-latches-and-master-slave-flip-flops) that a D flip-flop captures input `D` in a cross-coupled CMOS inverter master loop and isolates `Q_m` at `posedge clk`.
When `D` changes inside the aperture window $T_W$ around `posedge clk`, the closed feedback loop traps a voltage right near its switching threshold $V_M$ instead of snapping immediately to `0 V` or $V_{\text{DD}}$.
Physically, the cross-coupled CMOS inverters act like a ball balanced on top of a symmetric hill.

At the exact peak, opposing transistor currents cancel, leaving the node stuck at an illegal mid-rail voltage known as **metastability**.
Tiny thermal fluctuations soon nudge the voltage off the peak by a small initial offset $v_0 \ne 0$.
Positive feedback then amplifies that imbalance exponentially until the output rails reliably to logic `0` or logic `1`.
Select an initial offset regime in the bistable hill diagram to see how $|v_0|$ dictates escape speed:

<MetastableHillDiagram />

Let $v(t)$ measure voltage deviation away from the switching midpoint $V_M$ up to logic **decision threshold** $V_{\text{th}}$.
Around $V_M$, symmetry gives magnitude growth $\frac{d|v|}{dt} = \frac{|v|}{\tau}$ for $0 < |v| \le V_{\text{th}}$, where **regeneration time constant** $\tau$ characterizes amplification speed.
Separating variables ($\frac{d|v|}{|v|} = \frac{dt}{\tau}$) and integrating from $|v(0)| = |v_0| > 0$ up to $V_{\text{th}}$ gives the **escape time** $t_{\text{esc}}$:

$$
\begin{aligned}
\int_{|v_0|}^{V_{\text{th}}} \frac{du}{u} &= \int_0^{t_{\text{esc}}} \frac{dt}{\tau} \\
\ln\!\left(\frac{V_{\text{th}}}{|v_0|}\right) &= \frac{t_{\text{esc}}}{\tau} \\
t_{\text{esc}} &= \tau \ln\!\left(\frac{V_{\text{th}}}{|v_0|}\right).
\end{aligned}
$$

Cutting $|v_0|$ in half adds a fixed $\tau \ln 2$ delay because every power of two scales logarithmically.
Yet no hard upper bound limits $t_{\text{esc}}$, because $|v_0|$ can fall arbitrarily close to zero.
Downstream logic fails whenever the latch stays unresolved past the circuit's **resolution margin** $t_{\text{res}}$ ($t_{\text{esc}} > t_{\text{res}}$) before the next clock edge.

### Quantifying Mean Time Between Failures

Asynchronous input edges arrive at random phases relative to the local clock $f_{\text{clk}}$.
We quantify synchronizer reliability using the statistical **Mean Time Between Failures** ($\text{MTBF}$), the average operating duration between unresolved events.
Each asynchronous transition at rate $f_{\text{data}}$ hits aperture $T_W$ with probability $f_{\text{clk}} T_W = T_W / T_{\text{clk}}$ ($T_W \le T_{\text{clk}}$), causing metastable entries at rate $f_{\text{clk}} f_{\text{data}} T_W$.

To convert that entry rate into an unresolved failure rate, suppose the trapped initial offset $v_0$ is uniformly distributed across $[-V_{\text{th}},\, V_{\text{th}}]$ inside the linear region around $V_M$.
From the exponential escape law ($t_{\text{esc}} > t_{\text{res}}$), the latch fails to settle within $t_{\text{res}}$ precisely when $|v_0| < V_{\text{th}}\, e^{-t_{\text{res}} / \tau}$, which occurs with fraction $e^{-t_{\text{res}} / \tau}$.
Multiplying entry rate by failure fraction yields the unresolved failure rate, whose reciprocal is $\text{MTBF}$:

$$
\begin{aligned}
\text{Failure Rate} &= f_{\text{clk}} f_{\text{data}} T_W \, e^{-t_{\text{res}} / \tau} \\
\text{MTBF} &= \frac{e^{t_{\text{res}} / \tau}}{f_{\text{clk}} f_{\text{data}} T_W}.
\end{aligned}
$$

Because $t_{\text{res}}$ sits inside the exponent, even a modest increase in resolution margin transforms an unsafe circuit into one that outlasts the hardware by orders of magnitude.

Consider a 50 MHz FPGA fabric ($T_{\text{clk}} = 20\text{ ns}$) sampling a 1 MHz asynchronous pin using a flip-flop with $\tau = 0.25\text{ ns}$ and aperture $T_W = 0.08\text{ ns}$.
Here $f_{\text{clk}} f_{\text{data}} T_W = 4{,}000\text{ s}^{-1}$, so giving a single flip-flop driving combinational logic only $t_{\text{res}} = 4.0\text{ ns}$ of slack ($e^{16}$) yields $\text{MTBF} = e^{16} / 4{,}000 \approx 2{,}222\text{ s}$ (about 37 minutes).
Dedicating one direct flip-flop-to-flip-flop stage with zero combinational gates raises resolution margin to $t_{\text{res}} = 18.5\text{ ns}$ ($e^{74} \approx 1.37 \times 10^{32}$), boosting $\text{MTBF}$ to roughly $10^{21}$ years.

Adjust the clock frequency, input toggle rate, resolution margin, and stage count to compare single-stage vs. two-stage reliability visually:

<MetastabilityExplorer />

**Takeaway**: Asynchronous inputs inevitably enter metastability when transitions hit the sampling aperture, and raising $t_{\text{res}}$ inside $\text{MTBF} \propto e^{t_{\text{res}}/\tau}$ turns minutes between failures into geological timescales.

## 2. Two-Stage Synchronizers and Clean Reset Bridges

Maximizing $t_{\text{res}}$ requires isolating the first capturing flip-flop behind a second flip-flop with nothing but direct copper wire between them.
One compact module handles both external serial data lines and safe hardware reset release.

### The Two-Flip-Flop Data Synchronizer

Inside [`cdc_sync`](../rtl/periph/cdc_sync.sv), parameter `STAGES` defaults to `2` flip-flops and `RESET_VAL` sets the async-reset level (`1'b1` for active-high-idle pins such as `rx_pin`, or `1'b0` to filter pushbutton `ext_rst_n` into system reset `sync_rst_n`).
Its ports pass `clk`, active-low reset (`rst_n`), raw input (`d_async`), and synchronized output (`q_sync`), isolating Stage 0 (`sync_pipe[0]`) from Stage 1 (`sync_pipe[STAGES-1]`).
Switch between Data Sync, Reset Bridge, and Multi-Bit Bus Hazard to inspect the active-low preset (`PRE_N`) and clear (`CLR_N`) flip-flop wiring and why parallel lanes corrupt counters:

<SynchronizerTopologyDiagram />

<!-- book-sync: cdc_sync['lint_off SYNCASYNCNET'..'assign q_sync'] -->
<<< @/systems/brain/rtl/periph/cdc_sync.sv#L49-L63

Two hardware details keep [`cdc_sync`](../rtl/periph/cdc_sync.sv) reliable across synthesis and place-and-route:
- **Zero inter-stage combinational logic**: Omitting gates between `sync_pipe[0]` and `sync_pipe[1]` leaves $T_{\text{clk}} - t_{\text{pcq}} - t_{\text{setup}} - t_{\text{route}}$ for metastability resolution, where $t_{\text{route}}$ is inter-stage wire delay.
- **Physical packing attributes**: Marking `sync_pipe` with `(* async_reg = "true", keep = "true" *)` packs adjacent registers into one logic tile for sub-nanosecond delay and stops Stage 0 duplication.

This two-stage pattern works strictly for **single-bit** signals (or slow handshakes) whose value changes infrequently relative to the clock.
Passing a raw multi-bit counter across two-flip-flop synchronizers fails because independent wire skew lets some bits resolve in cycle $k$ while neighboring bits resolve in cycle $k+1$, fabricating a bogus intermediate code.

### Asynchronous Assert and Synchronous Reset Release

A mechanical reset button or power supervisor drops active-low `rst_n` asynchronously whenever trouble strikes, even if the system clock has temporarily stopped.
Wait until a clock edge to notice a reset pulse and a frozen circuit might never clear, so **reset assertion** must remain asynchronous (`negedge rst_n`).

Releasing `rst_n` back to `1`, however, poses a hidden **reset recovery** hazard identical to setup-time violations on `D`.
If raw external reset rises right next to `posedge clk`, slight copper skew lets half of a state machine wake up on clock cycle $k$.
Meanwhile, the other half stays frozen until cycle $k+1$, launching the circuit into an illegal state.

Wiring [`cdc_sync`](../rtl/periph/cdc_sync.sv) with `.rst_n(ext_rst_n)`, `.d_async(1'b1)`, `RESET_VAL = 1'b0`, and `.q_sync(sync_rst_n)` solves both halves simultaneously:
1. When `ext_rst_n` drops to `0`, `negedge rst_n` clears both stages of `sync_pipe` to `0` immediately (zero cycles), halting all downstream logic safely.
2. When `ext_rst_n` returns to `1`, `1'b1` shifts through Stage 0 and Stage 1 so `sync_rst_n` rises synchronously for every downstream flip-flop together.

Switch between the bridged and unbridged waveforms and move the external release edge to inspect how the reset bridge eliminates recovery skew:

<ResetBridgeTimingDiagram />

Because `sync_rst_n` feeds downstream `always_ff @(posedge clk or negedge sync_rst_n)` blocks, [`cdc_sync.sv`](../rtl/periph/cdc_sync.sv) documents a local waiver for Verilator's `SYNCASYNCNET` warning (which flags register outputs driving async resets).

**Takeaway**: One parameterized `cdc_sync` shift chain protects single-bit asynchronous inputs when `RESET_VAL = 1'b1` and synthesizes a glitch-free async-assert, sync-deassert reset bridge when wired with `d_async = 1'b1` and `RESET_VAL = 1'b0`.

## 3. Serial Framing and Fractional Oversampling

Once `rx_pin` crosses into the local clock domain via `cdc_sync` as synchronized signal `rx_sync`, we decode asynchronous serial bytes without sharing a separate clock wire.
Both the USB debug console (`UART0`, 115,200 baud) and the 2 Mbps vision bridge (`UART1`) carry data over one wire.
Each pair of endpoints agrees on nominal bit duration $T_{\text{bit}} = 1 / f_{\text{baud}}$ and wraps every byte in framing edges.

### The 8N1 Serial Frame Contract

An idle serial line rests at logic `1` so disconnected or powered-down cables stay quiet.
To send one byte in standard 8N1 format (8 data bits, no parity bit, 1 stop bit), the transmitter drives ten consecutive slots of duration $T_{\text{bit}}$:

| Frame Slot | Wire Level | Duration | Receiver Action |
| :--- | :---: | :---: | :--- |
| **Idle** | `1` | $\ge 0$ | Wait for falling `1 -> 0` start edge |
| **Start Bit** | `0` | $1\,T_{\text{bit}}$ | Start bit timer; validate `0` at midpoint ($0.5\,T_{\text{bit}}$) |
| **Data `D0`..`D7`** | `byte[0]`..`byte[7]` | $8\,T_{\text{bit}}$ | Sample each bit LSB-first at $1.5,\, 2.5,\, \dots,\, 8.5\,T_{\text{bit}}$ |
| **Stop Bit** | `1` | $1\,T_{\text{bit}}$ | Verify `1` at $9.5\,T_{\text{bit}}$; push byte or flag framing error |

Sending least-significant bit `D0` first lets the receiver shift incoming bits rightward into an 8-bit shift register (`{rx_sync, rx_shift[7:1]}`) so `D0` lands in Bit 0 after eight shifts.
Select a preset or toggle individual bits to inspect the exact 8N1 wire waveform for `'A'` (`0x41`) and other bit patterns:

<UartFrameExplorer />

### Why 16x Oversampling and Clock-Drift Bounds Matter

Because the receiver lacks the sender's clock, it synchronizes to the falling Start edge and counts local clock cycles to sample near each bit's midpoint.
Sampling once per nominal bit period fails in two ways: brief noise dips trigger false starts, and oscillator mismatch $\delta = (f_{\text{tx}} - f_{\text{rx}}) / f_{\text{rx}}$ accumulates across ten bits.

Dividing each nominal bit into 16 sub-intervals (**16x oversampling**) solves both failure modes:
- **Start-edge glitch rejection**: After detecting `rx_sync = 0`, the receiver counts 8 ticks to index `7` ($0.5\,T_{\text{bit}}$) and aborts back to idle if the line already returned to `1`.
- **Center-bit alignment**: Advancing 16 ticks between subsequent samples hits $1.5, 2.5, \dots, 9.5\,T_{\text{bit}}$ right in the center of every bit eye.

How much frequency mismatch $|\delta|$ can 16x oversampling tolerate before missing the Stop bit?
Counting $(k + 0.5)$ local receiver bit periods ($T_{\text{rx}} = 1/f_{\text{rx}}$) against the transmitter's bit period $T_{\text{bit}} = 1/f_{\text{tx}}$ places sample $k$ at $(k + 0.5)(1 + \delta)\,T_{\text{bit}}$, shifted by $+(k + 0.5)\,\delta\,T_{\text{bit}}$.
Up to $\pm \frac{1}{16}\,T_{\text{bit}}$ of start-edge quantization error also enters before the first oversample tick.
For the Stop-bit sample at $9.5\,T_{\text{bit}}$ to stay strictly inside open window $(9.0,\, 10.0)\,T_{\text{bit}}$ (within $\pm 0.5\,T_{\text{bit}}$ of center $9.5\,T_{\text{bit}}$):

$$
\begin{aligned}
9.5\,|\delta| + \frac{1}{16} &< \frac{1}{2} \\
9.5\,|\delta| &< \frac{7}{16} \\
|\delta| &< \frac{7}{152} \approx 4.61\%.
\end{aligned}
$$

Sweep remote clock drift in the eye diagram to observe how sample instants and the $\pm\frac{1}{16}\,T_{\text{bit}}$ quantization band shift inside $\pm 4.61\%$:

<OversamplingDriftVisualizer />

Typical quartz crystals drift by less than $\pm 0.01\%$ ($\pm 100$ parts per million), leaving more than a $400\times$ safety margin while tolerating $\pm 3.5\%$ uncalibrated clocks.
The receiver must also return immediately to idle after checking Stop at $9.5\,T_{\text{rx}}$.
At $+3.5\%$ remote drift, waiting until $10.0\,T_{\text{rx}}$ reaches $10.35\,T_{\text{bit}}$, missing the next Start edge at $10.0\,T_{\text{bit}}$ ($10 / 1.035 \approx 9.66\,T_{\text{rx}}$).

### Exact Fractional Bresenham Oversampling

[Appendix A](../reference/rv32_reference.md#clint-and-uart0-register-map) (introduced in [Chapter 2](02_isa_and_binary_arithmetic.md#monotonic-timer-and-serial-console)) defines `UartReg.BAUDDIV` as the integer number of system clock cycles per serial bit.
That equals 434 at 50 MHz and 115,200 baud, 234 at 27 MHz and 115,200 baud, and 25 at 50 MHz and 2 Mbps.
Generating a 16x tick by naive integer division (`bauddiv / 16`) introduces dangerous rounding error:

| Configuration (`CLK_HZ` / Baud) | Exact `BAUDDIV` | Naive `BAUDDIV // 16` | Naive Bit Error | Fractional Bresenham Error |
| :--- | :---: | :---: | :---: | :---: |
| 50 MHz / 115,200 | `434` | `27` ($16 \times 27 = 432$) | $-0.46\%$ | $0.00\%$ (434 clocks) |
| 27 MHz / 115,200 | `234` | `14` ($16 \times 14 = 224$) | $-4.27\%$ | $0.00\%$ (234 clocks) |
| 50 MHz / 2,000,000 | `25` | `1` ($16 \times 1 = 16$) | $-36.00\%$ | $0.00\%$ (25 clocks) |

At 2 Mbps (`BAUDDIV = 25`), integer truncation `25 // 16 = 1` shortens each bit period by $36\%$ (running $56.25\%$ too fast in baud rate), ruining every byte.
Even at 27 MHz and 115,200 baud, truncation burns $4.27\%$ out of our $4.61\%$ drift budget before accounting for cable or crystal mismatch.

Instead of dividing by 16, we adapt Bresenham's integer line-drawing accumulator to distribute 16 evenly spaced ticks across any effective divisor $D = \max(16,\, \text{bauddiv}) \ge 16$.
Starting from $a_0 = 0$, each clock edge advances accumulator $a_k$ by $+16$ modulo $D$ and emits tick $q_k = \mathbf{1}[a_k + 16 \ge D]$, where indicator $\mathbf{1}[\cdot]$ equals $1$ when true and $0$ otherwise:

$$
\begin{aligned}
q_k &= \mathbf{1}[a_k + 16 \ge D], \qquad a_{k+1} = a_k + 16 - q_k D \\
\sum_{k=0}^{D-1} q_k &= \frac{a_0 - a_D + 16D}{D} = 16 \quad \text{whenever } a_D = a_0.
\end{aligned}
$$

Because $0 + 16D = 16 \cdot D$, after every $D$ clock cycles the remainder $a_D$ returns identically to $a_0 = 0$.
For $D = 25$ at 2 Mbps, $(a_k \xrightarrow{q_k} a_{k+1})$ steps $0 \xrightarrow{0} 16$, $16 \xrightarrow{1} 7$, $7 \xrightarrow{0} 23$, $23 \xrightarrow{1} 14$, $\dots$, closing at $a_{25} = 0$ with 16 ticks.
That guarantees **zero cumulative bit-rate error** ($0.00\%$) across every divisor $D \ge 16$ with individual tick jitter bounded below 1 system clock.
Inside [`rx_bresenham_tick`](../rtl/periph/uart_rx.sv#L65-L70), where $D$ is `eff_bauddiv = max(16, bauddiv_reg)`, signals `rx_os_acc`, `rx_os_tick`, and `rx_os_next` compute $a_k$, $q_k$, and $a_{k+1}$ without 33-bit overflow by subtracting `MIN_OS_DIV` (`16`):

<!-- book-sync: rx_bresenham_tick -->
<<< @/systems/brain/rtl/periph/uart_rx.sv#L65-L70

**Takeaway**: Standard 8N1 frames plus 16x oversampling tolerate up to $\pm 4.61\%$ oscillator mismatch, and a 32-bit Bresenham fractional accumulator eliminates integer-truncation drift across both 115,200 baud and 2 Mbps links.

## 4. Circular Byte Queues and Serial Controller

Because a 50 MHz processor executes over four thousand clock cycles during a single 115,200-baud byte (4,340 cycles), polling one byte at a time would stall CPU bursts or drop incoming bytes.
Adding 16-byte TX and RX **First-In, First-Out** (FIFO) queues decouples processor bus writes from slow serial wire timing.

### Circular FIFO Pointers, Occupancy Count, and Synthesis

Each queue instantiates [`sync_fifo.sv`](../rtl/periph/sync_fifo.sv), pairing a 16-entry byte array (`mem`) with 4-bit wraparound indices `wr_ptr` and `rd_ptr` plus a 5-bit occupancy counter `count` spanning `0..16`.
Using an explicit `count` register eliminates the classic circular-buffer ambiguity where `wr_ptr == rd_ptr` occurs both when empty (`count == 0`) and when full (`count == 16`).

Step through `Push`, `Pop`, `Fill`, and `Simultaneous Push + Pop` to observe how `wr_ptr`, `rd_ptr`, and `count` update without colliding:

<CircularFifoVisualizer />

Consider the boundary case in [`fifo_ctrl`](../rtl/periph/sync_fifo.sv#L79-L102) when the RX FIFO is full (`count == 16`).
Suppose software reads `RXDATA` (`pop_valid = 1`) on the exact clock edge when a newly finished frame arrives (`push_valid = 1`).
Both operations must complete on that edge without pulsing `rx_overrun` (`push_drop`), the 1-cycle overflow flag raised when `push_valid` meets `full && !pop_en`.
Setting `ALLOW_FULL_PUSH_ON_POP = 1'b1` on `u_rx_fifo` in [`uart.sv`](../rtl/periph/uart.sv) enables `push_en = push_valid && (!full || (ALLOW_FULL_PUSH_ON_POP && pop_en))`, completing the simultaneous handoff while keeping `count` unchanged when both assert together:

<!-- book-sync: fifo_ctrl -->
<<< @/systems/brain/rtl/periph/sync_fifo.sv#L79-L102

Just as [Chapter 3](03_arithmetic_datapath_and_register_file.md#fpga-lookup-table-ram-vs-flip-flop-arrays) omitted bulk array resets on `regfile.sv`, `mem` inside `sync_fifo.sv` omits per-byte reset loops.
Whereas Chapter 3's 1,024-bit `regfile` crossed Gowin's LUT-RAM threshold and mapped to `RAM16SDP4`, each 128-bit `16 x 8` FIFO sits below that threshold ([Chapter 1](01_digital_silicon_and_fpga_architecture.md#memory-tiers-and-systemverilog-array-synthesis)).
Yosys therefore maps both the TX and RX `mem` arrays onto compact `DFFE` flip-flop banks while resetting only the pointers and counts.

### Full-Duplex TX/RX State Machines and MMIO Contract

Independent [`uart_tx`](../rtl/periph/uart_tx.sv) and [`uart_rx`](../rtl/periph/uart_rx.sv) finite-state machines (`typedef enum logic` registers updated in a single `always_ff` block with glitch-free registered outputs, building on [Chapter 1](01_digital_silicon_and_fpga_architecture.md#finite-state-machines-in-hardware)) run concurrently inside [`uart`](../rtl/periph/uart.sv) so outgoing transmissions never block incoming frames:
- **Transmitter (`TX_IDLE`, `TX_START`, `TX_DATA`, `TX_STOP`)**: Pops front byte (`tx_head`) when `!tx_empty`, drives registered `tx_pin`, shifts `D0..D7` LSB-first every `eff_bauddiv` clocks, and holds Stop (`1'b1`).
- **Receiver (`RX_IDLE`, `RX_START`, `RX_DATA`, `RX_STOP`, `RX_WAIT_IDLE`)**: Triggers on `!rx_sync`, checks Start at tick `7`, shifts 8 data bits every 16 ticks, and flags Stop errors.

Holding in `RX_WAIT_IDLE` until `rx_sync` returns high prevents a held-low break wire from fabricating repeated garbage bytes.
Switch between the RX and TX engines and click any state pill to inspect its transition guards interactively:

<UartFsmDiagram />

The bus interface implements the exact zero-wait MMIO contract established in [`oracle.py`](../sim/oracle.py) and [Appendix A](../reference/rv32_reference.md#clint-and-uart0-register-map):

| Offset | Register | Read Behavior | Write Behavior | Reset Default |
| :---: | :--- | :--- | :--- | :--- |
| `0x0` | `TXDATA` | Returns `32'd0` | Pushes `bus_wdata[7:0]` if `!tx_full` | Empty |
| `0x4` | `RXDATA` | Exposes `rx_head` and pops RX FIFO | Ignored | Empty |
| `0x8` | `STATUS` | `Bit 2` `RX_VALID` (`~rx_empty`), `Bit 1` `TX_EMPTY` (`tx_empty && !tx_busy`), `Bit 0` `TX_READY` (`~tx_full`) | Ignored (read-only) | `32'h0000_0003` |
| `0xC` | `BAUDDIV` | Returns programmed `bauddiv_reg` | Stores `max(1, bus_wdata)` | `CLK_HZ / DEFAULT_BAUD` |

Writing `BAUDDIV = 0` clamps stored `bauddiv_reg` to `1` for exact `oracle.py` readback parity.
Meanwhile, both TX and RX state machines share `eff_bauddiv = max(16, bauddiv_reg)` so sub-16 register values never cause divider underflow.

**Takeaway**: Explicit occupancy counters keep simultaneous push+pop FIFO operations exact, registered TX/RX state machines guard against glitches and held-low framing errors, and the MMIO registers match the golden `Oracle` contract bit-for-bit.

## 5. Standalone FPGA Wrapper and Simulation Verification

Before waiting for the full RISC-V processor core, we wrap `cdc_sync` and `uart` in a standalone FPGA circuit that can immediately echo characters on real 27 MHz silicon.

### The 27 MHz Tang Primer 20K Echo Wrapper

[`uart_echo_top`](../rtl/uart_echo_top.sv) configures `CLK_HZ = 27_000_000` (`DEFAULT_BAUDDIV = 234` at 115,200 baud) to match the Sipeed Tang Primer 20K onboard crystal.
It passes pushbutton `rst_n_async` through a `cdc_sync` reset bridge and pairs combinational MMIO mux `echo_mmio_drive` (`uart_bus_addr`, `uart_bus_we`, `uart_bus_wdata`) with sequential FSM `echo_fsm_seq`:

<!-- book-sync: echo_fsm_seq['case (echo_state)'..'endcase'] -->
<<< @/systems/brain/rtl/uart_echo_top.sv#L135-L159

When `uart_bus_ready` is high and `STATUS` reports both `RX_VALID` (`Bit 2`) and `TX_READY` (`Bit 0`), `ECHO_READ` latches `RXDATA` into `echo_byte` while `echo_mmio_drive` drives a zero-wait `TXDATA` write on `ECHO_WRITE`.
Two LED outputs report live hardware status: `led_tx_active = !tx_idle_status` glows while TX is active or `TX_EMPTY` is low, and sticky `led_rx_err` latches `rx_frame_err || rx_overrun`.

### Cocotb Simulation and Gowin Synthesis Audit

[`test_uart.py`](../tb/test_uart.py) compiles `cdc_sync.sv`, `sync_fifo.sv`, `uart_tx.sv`, `uart_rx.sv`, `uart.sv`, `uart_echo_top.sv`, and [`uart_tb_top.sv`](../tb/uart_tb_top.sv) under Verilator (`-Wall`) and runs five test groups covering eight verification scenarios:
1. **CDC and Reset Bridge**: Confirms immediate async reset assertion (`1 -> 0` and `0 -> 1`), exact 2-rising-edge synchronous reset release, and 2-cycle `d_async -> q_sync` pipeline latency.
2. **Oracle MMIO Parity**: Verifies reset defaults, unmapped-offset zero reads, read-only `STATUS`, `BAUDDIV = 0 -> 1` clamping (16-cycle floor TX check), and destructive `RXDATA` pops lockstep against [`Oracle`](../sim/oracle.py#L373-L819).
3. **115,200 and 2 Mbps Loopback**: Checks exact LSB-first TX bit widths and RX recovery across `0x00`, `0x55`, `0xAA`, `0xFF`, and `'A'` (`0x41`).
4. **Clock Drift, Glitches, and Framing Errors**: Injects back-to-back zero-idle frames at $\pm 3.5\%$ remote baud mismatch, sub-half-bit low glitches (120 ns at 2 Mbps), and missing Stop bits:

<!-- book-sync: test_uart_clock_drift_and_glitch_rejection['for factor in'..'assert await watcher is True'] -->
<<< @/systems/brain/tb/test_uart.py#L285-L305

5. **FIFO Capacity, Simultaneous Push+Pop, Mid-Flight Reset, Full Duplex, and Echo**: Verifies 16-byte limits, `rx_overrun`, same-cycle push+pop, mid-frame reset recovery, 2 Mbps full duplex, and 27 MHz `uart_echo_top` echo.

Running `yosys synth_gowin` (`check -assert`) across `cdc_sync`, `uart`, and `uart_echo_top` confirms zero inferred latches and zero warnings.
Yosys maps `uart_echo_top` onto native Gowin LUT4s, MUX2s, carry cells, and resettable flip-flop primitives (`DFFC`, `DFFCE`, `DFFE`, `DFFP`, `DFFPE`) with zero unmapped cells.

**Takeaway**: Driving `uart` through a 3-state MMIO echo loop validates the complete register, CDC, FIFO, and oversampling pipeline in simulation and synthesizes to Gowin FPGA primitives ahead of bench bring-up.

## Key Ideas

Core mental models and hardware invariants for clock-domain crossings and asynchronous serial framing:

- **Exponential metastability escape**: A latch caught near its threshold $V_M$ diverges as $v(t) = v_0 e^{t/\tau}$, giving $\text{MTBF} = e^{t_{\text{res}}/\tau} / (f_{\text{clk}} f_{\text{data}} T_W)$.
- **Back-to-back 2-FF isolation**: Placing zero combinational logic between Stage 0 and Stage 1 inside `cdc_sync` maximizes $t_{\text{res}}$ for single-bit pins, while multi-bit buses require handshakes or FIFOs to avoid skew corruption.
- **Async assert, sync reset release**: Wiring `cdc_sync` with `d_async = 1'b1` and `RESET_VAL = 1'b0` halts logic immediately on `negedge rst_n` yet wakes every flip-flop on one clean rising clock edge.
- **16x oversampling vs. drift**: Sampling start at midpoint tick `7` rejects sub-half-bit glitches while 16-tick spacing tolerates up to $\pm 4.61\%$ oscillator mismatch across a 10-bit 8N1 frame.
- **Fractional Bresenham ticks**: Accumulating $+16 \pmod{\text{eff\_bauddiv}}$ emits exactly 16 ticks per bit period, eliminating the $4.3\%$–$36\%$ integer-truncation error of `bauddiv // 16`.
- **Count-disambiguated circular FIFOs**: Tracking a 5-bit `count` alongside 4-bit pointers separates empty (`0`) from full (`16`) and supports same-cycle push+pop without overrun.

## Check Your Understanding

Verify your grasp of each mechanism and tradeoff by answering these questions and checking the linked section:

1. Why does inserting even a single small multiplexer between Stage 0 and Stage 1 of a two-flip-flop synchronizer sharply degrade $\text{MTBF}$? ([Quantifying Mean Time Between Failures](#quantifying-mean-time-between-failures))
2. Why can a two-flip-flop synchronizer safely pass a single-bit serial line across clock domains yet corrupt a raw 4-bit binary counter? ([The Two-Flip-Flop Data Synchronizer](#the-two-flip-flop-data-synchronizer))
3. Why must reset assertion be asynchronous while reset release must be synchronous on `posedge clk`? ([Asynchronous Assert and Synchronous Reset Release](#asynchronous-assert-and-synchronous-reset-release))
4. Why does naive integer division `bauddiv // 16` fail at 2 Mbps on a 50 MHz clock, and how does the Bresenham accumulator achieve zero cumulative frequency error? ([Exact Fractional Bresenham Oversampling](#exact-fractional-bresenham-oversampling))
5. Why must the 16x UART receiver return immediately to `RX_IDLE` after checking the Stop bit at $9.5\,T_{\text{rx}}$ rather than waiting until $10.0\,T_{\text{rx}}$? ([Why 16x Oversampling and Clock-Drift Bounds Matter](#why-16x-oversampling-and-clock-drift-bounds-matter))

::: info Upcoming in Chapter 4
The second half of this chapter moves from Verilator simulation onto physical 3.3 V hardware by flashing the `uart_echo_top` bitstream onto the Tang Primer 20K FPGA dock.
We will then wire a 24 MHz USB logic analyzer safely without 5 V over-voltage and decode live 115,200-baud 8N1 serial frames on the bench.
:::
