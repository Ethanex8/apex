# Tang Primer 20K Bench 1 Execution Card (`brain-05`)

Physical hardware verification for [`uart_echo_top.sv`](../../rtl/uart_echo_top.sv) wrapped by [`uart_echo_dock.sv`](./uart_echo_dock.sv) on the **Sipeed Tang Primer 20K Dock** (`GW2A-LV18PG256C8/I7`, 27 MHz onboard oscillator, 115,200 baud 8N1).

> [!IMPORTANT]
> **Keep `brain-05` Open Until Real Measurements Return**:
> This directory prepares the bitstream, constraints, and bench instructions ahead of hardware arrival. Run these steps at your workbench, then paste your serial output and PulseView measurements back so we can author Chapter 3 Section 6 (*Hardware Lab*) and approve `brain-05`.

---

## 1. Order 1 Hardware Checklist (BOM Check)

Before sitting down at the bench, verify every item from [BOM Order 1](../../pcb/BOM.md#order-1--phase-1-brain-05-week-2--about-66):

1. **Sipeed Tang Primer 20K Dock Kit** (~$45) — must include **both** the `SODIMM-204` Core SOM (`GW2A-LV18PG256C8/I7`) **and** the **Dock** baseboard (has the onboard `BL702` USB-JTAG/UART bridge and USB-C cable). *Do not buy Core-only, Lite Kit, or Tang Primer 25K.*
2. **24 MHz 8-Channel FX2LP USB Logic Analyzer** (~$15, `CY7C68013A`, `PulseView` / `sigrok` compatible).
3. **Male-to-Female 2.54 mm Dupont Jumper Wires** (~$6, 10–20 cm) — needed because the Dock's PMOD sockets are **female** `2x6` headers and the FX2LP pod has a **male** `2x5` header.
4. *(If using a USB-C-only laptop)* A **USB-C to dual USB-A hub** so both the Tang Primer Dock (USB-C) and the FX2LP pod (Mini-B / USB-A) plug in simultaneously.

---

## 2. Pre-Power Safety & Board Setup

1. **Seat the Core SOM with all cables unplugged**: Align the `SODIMM-204` notch on the Core board with the Dock socket, push gently at ~30°, and press flat until both side clips snap shut.
2. **Check the Dock hardware revision** (printed on the Dock silkscreen):
   - **Earlier than `V3714`**: Slide **DIP switch 1 DOWN** to enable the Core SOM (otherwise `LED0`/`LED1` stay lit and JTAG cannot see the FPGA).
   - **`V3714` or newer**: Leave the DIP switch alone; board reconfigure is handled by button `S4`.
3. **Protect 3.3 V FPGA I/O pins (NEVER connect 5 V)**:
   - The `GW2A-LV18PG256C8/I7` pins are **strictly 3.3 V and NOT 5 V tolerant**.
   - Connect **only** `GND` and `CH0..CH3` from the FX2LP analyzer to PMOD0.
   - **Do NOT** connect any `VCC`, `+5V`, or `+3V3` pin between the logic analyzer and the Dock.

---

## 3. Exact PMOD0-to-FX2LP Wiring

`uart_echo_dock` mirrors the onboard UART and status LEDs onto **PMOD0** (labeled `PMOD0` / `MIC ARRAY` near the `JTAG/UART` edge of the Dock) so you can probe live signals with Dupont wires and zero soldering:

```text
Tang Primer 20K Dock — PMOD0 (2x6 Female Header)      FX2LP Analyzer (2x5 Male)
+----------+----------+                               +-----------+-----------+
|  +3V3    |   +3V3   |  <-- LEAVE UNCONNECTED!       |    CH0    |    CH1    |  <- T6, P6
|   GND    |   GND    |  <-- Wire GND -> FX2LP GND    |    CH2    |    CH3    |  <- T7, R8
|    T9    |    P9    |      (unused)                 |    CH4    |    CH5    |
|    T8    |    P8    |      (unused)                 |    CH6    |    CH7    |
|    T7    |    R8    |  <-- CH2 (tx_active), CH3     |    CLK    |    GND    |  <- PMOD0 GND
|    T6    |    P6    |  <-- CH0 (uart_rx), CH1 (tx)  +-----------+-----------+
+----------+----------+
```

| Dock Pin (PMOD0) | FPGA Ball | Signal in `uart_echo_dock` | FX2LP Channel | What It Shows |
| :---: | :---: | :--- | :---: | :--- |
| `GND` | — | Ground reference | `GND` | Common return reference (connect first) |
| `T6` | `T6` | `probe_rx` (`uart_rx`) | `CH0` | Incoming host PC → FPGA 115,200 8N1 bytes |
| `P6` | `P6` | `probe_tx` (`uart_tx`) | `CH1` | Outgoing FPGA → host PC echoed 8N1 bytes |
| `T7` | `T7` | `probe_tx_active` | `CH2` | High (`1`) while TX FIFO/shifter is busy |
| `R8` | `R8` | `probe_rx_err` | `CH3` | Sticky high (`1`) on framing error / overrun |

---

## 4. Build, Flash, and Serial Terminal Commands

Run these from the repository root on your host computer:

### Step A — Provision tools and build the bitstream

```bash
bash systems/brain/scripts/setup_tools.sh
source .tools/env.sh
bash systems/brain/scripts/build_bitstream.sh uart_echo
```

Verify the output reports `27` MHz timing closure (`PASS`) and generates `systems/brain/fpga/build/uart_echo/uart_echo.fs`.

### Step B — Flash volatile SRAM over USB-C

Plug a USB-A-to-USB-C cable into the Dock port labeled **USB-JTAG&UART** (the `BL702` side, *not* the `USB3317` OTG port):

```bash
# Linux (may require sudo or udev rules for FTDI/BL702 USB JTAG) / macOS (brew install openfpgaloader):
bash systems/brain/scripts/build_bitstream.sh uart_echo --flash
```

*(Optional)* To write persistently to SPI Flash across power cycles, pass `--flash-persist` instead of `--flash`. On Linux, if `openFPGALoader` reports permission denied, either run with `sudo` or add standard `udev` rules for `0403:6010` / `349e:0011` and re-plug the USB cable.

### Step C — Open the 115,200 8N1 serial console

The `BL702` chip exposes **two** serial ports (`JTAG` on the first interface, `UART` on the second interface):

- **Linux**: typically `/dev/ttyUSB1` (check `ls -l /dev/ttyUSB* /dev/ttyACM*`)
- **macOS**: typically `/dev/cu.usbserial-*` or `/dev/cu.usbmodem*` (pick the higher-numbered port)

```bash
# Using Python pyserial miniterm (cross-platform):
uv run --with pyserial python -m serial.tools.miniterm /dev/ttyUSB1 115200
# Or on Linux with picocom / screen:
# picocom -b 115200 /dev/ttyUSB1
```

> [!TIP]
> **Known `BL702` First-Open Quirk**: On some hosts the `BL702` USB-UART bridge buffers or drops bytes on the very first serial-port open after power-on. If typing shows no echo initially, close the serial terminal, reopen it once, and type `APEX` again.

---

## 5. Logic-Analyzer Capture (`PulseView` / `NeoSigrok` / `sigrok-cli`)

> [!NOTE]
> **Apple Silicon Macs**: Legacy `PulseView` builds can fail to launch on Apple Silicon. Use `NeoSigrok` (`brew install --cask neosigrok` or upstream release) or `sigrok-cli` (`brew install sigrok-cli`), both of which drive the exact same `fx2lafw` driver for the 24 MHz FX2LP pod.

### Option 1: GUI (`PulseView` / `NeoSigrok`)
1. Select driver **`fx2lafw`**.
2. Set sample rate to **24 MHz** and sample depth to **5 M samples** (~208 ms window).
3. Enable channels `CH0` (`RX`), `CH1` (`TX`), `CH2` (`tx_active`), `CH3` (`rx_err`).
4. Set a **Falling-Edge Trigger** on `CH0` (`uart_rx` Start bit).
5. Add **two UART protocol decoders** (`115200` baud, `8` data bits, `No parity`, `1` stop bit, `LSB-first`, `ASCII` format): one attached to `CH0`, one attached to `CH1`.
6. Click **Run**, then type `APEX` in your serial terminal.

### Option 2: CLI (`sigrok-cli`)
```bash
sigrok-cli -d fx2lafw --config samplerate=24M --samples 2M \
  --channels D0=RX,D1=TX,D2=TX_ACT,D3=RX_ERR \
  --triggers D0=f \
  -P uart:rx=D0:baudrate=115200:format=ascii,uart:tx=D1:baudrate=115200:format=ascii \
  -o /tmp/brain05_uart_echo.sr
```

---

## 6. Expected Bench Measurements & Return Checklist

| Check | Expected Value | What It Verifies |
| :--- | :--- | :--- |
| **Serial echo (`115200 8N1`)** | Typing `APEX` echoes `APEX` immediately | End-to-end 27 MHz clock, `cdc_sync`, 16x UART, and `BL702` link |
| **Bit width (`T_bit`)** | `234 / 27 MHz = 8.667 µs` (nominal `8.681 µs`, **`-0.16%`** error) | Exact fractional `DEFAULT_BAUDDIV = 234` timing on silicon |
| **10-bit 8N1 frame width** | `~86.7 µs` (`Start + 8 data + Stop`) | Stop-bit alignment and zero cumulative baud drift |
| **RX → TX turnaround gap** | `~2–4` cycles after `RX` Stop sample (~`100 ns` past `9.5 T_bit` = ~`4.3 µs` before RX frame finishes, so TX Start begins right around RX Stop end) | `ECHO_POLL -> ECHO_READ -> ECHO_WRITE` zero-wait MMIO loop |
| **Dock `LED5` (`L16`)** | Flashes ON (`0`) while TX is active (`CH2 = 1`) | Active-low Dock LED wiring |
| **Framing-error check (`LED4` `L14`)** | Briefly set terminal to **`9600` baud**, press a key → `LED4` lights (`CH3 = 1`); press Dock **`S0`** (`T10`) → `LED4` turns OFF (`CH3 = 0`) | Sticky `rx_frame_err` capture and `S0` async-assert/sync-release reset bridge |

When your weekend bench run succeeds, share:
1. Confirmation that typing characters at `115200 8N1` echoed cleanly (and the `9600`-baud `LED4` + `S0` reset check).
2. Measured bit period (`µs`), 10-bit frame duration (`µs`), and screenshot or `sigrok-cli` decode output from `CH0`/`CH1`.
