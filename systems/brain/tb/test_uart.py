"""Cocotb + Verilator hardware testbench for `cdc_sync.sv`, `uart.sv`, and `uart_echo_top.sv`.

Purpose:
  Verify two-stage clock-domain synchronization latency and async-assert /
  sync-deassert reset bridging, 8N1 serial framing at 115,200 and 2,000,000 baud,
  fractional 16x oversampling under +/-3.5% clock drift, glitch and framing-error
  rejection, 16-byte TX/RX FIFO backpressure and simultaneous push/pop behavior,
  `Oracle` UART0 MMIO parity, mid-flight reset recovery, and standalone 27 MHz
  `uart_echo_top` loopback with status/error LED diagnostics.

Usage:
  source .tools/env.sh
  make -C systems/brain/tb MODULE=test_uart

Invariants:
  - `cdc_sync` asserts `q_sync = RESET_VAL` immediately upon `negedge rst_n` and
    releases `q_sync` synchronously on the 2nd rising `clk` edge after deassertion.
  - `uart` MMIO matches `Oracle` `Uart0` register offsets (`0x0..0xC`), status
    bits, destructive `RXDATA` pop, unmapped-offset zero reads, and `BAUDDIV` `0 -> 1` clamp.
  - Fractional Bresenham 16x oversampling receives zero-idle back-to-back bytes
    cleanly at +/-3.5% remote baud drift while rejecting sub-half-bit low glitches.
"""

from __future__ import annotations

import random
import sys
from pathlib import Path
from typing import Any

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge, Timer

BRAIN_SIM_DIR = Path(__file__).resolve().parents[1] / "sim"
if str(BRAIN_SIM_DIR) not in sys.path:
    sys.path.insert(0, str(BRAIN_SIM_DIR))

from oracle import (  # noqa: E402 — sys.path adjusted for repo-local sim package
    BYTE_MASK,
    MASK32,
    UART0_BASE,
    UART0_BAUDDIV,
    UART0_RXDATA,
    UART0_STATUS,
    UART0_STATUS_RX_VALID,
    UART0_STATUS_TX_EMPTY,
    UART0_STATUS_TX_READY,
    UART0_TXDATA,
    Oracle,
)

SYS_CLK_PERIOD_NS = 20          # 50 MHz system clock period (ns)
ECHO_CLK_PERIOD_NS = 37         # ~27.03 MHz Tang Primer 20K onboard clock period (ns)
PROP_SETTLE_NS = 1              # Settle delay after clock/async edges (ns)
RESET_HOLD_CYCLES = 3

SYS_DEFAULT_BAUDDIV = 434       # 50_000_000 // 115_200
BAUDDIV_2MBPS = 25              # 50_000_000 // 2_000_000
BAUDDIV_FAST_SIM = 16           # Minimum 1x-per-cycle 16x oversampling divisor
SYS_BIT_2MBPS_NS = 500          # 1 / 2_000_000 s in nanoseconds (500 ns)
SYS_BIT_FAST_NS = BAUDDIV_FAST_SIM * SYS_CLK_PERIOD_NS
SYS_BIT_115K_NS = SYS_DEFAULT_BAUDDIV * SYS_CLK_PERIOD_NS
ECHO_BIT_NS = 8_681             # 1 / 115_200 s in nanoseconds (~8.68 us)
TX_SAMPLE_TIMEOUT_NS = 250_000  # Upper bound waiting for TX start edge at 115,200 baud (~87 us/byte)
ECHO_FRAME_TIMEOUT_NS = 400_000 # >= 2-frame RX+TX echo turnaround budget at 27 MHz / 115,200 baud
TX_POLL_MIN_STEP_NS = 5         # Minimum polling granularity when waiting for TX start bit
TX_POLL_DIVISOR = 20            # Sample TX idle line 20x per nominal bit time
RX_SYNC_MARGIN_CYCLES = 20      # Extra cycles past frame end for 2-FF CDC + FIFO push settle
DRIFT_NEG_FACTOR = 0.965        # -3.5% remote clock rate (longer bit period / 0.965)
DRIFT_POS_FACTOR = 1.035        # +3.5% remote clock rate (shorter bit period / 1.035)

FIFO_DEPTH = 16
BYTE_CARDINALITY = 256
STATUS_IDLE_EMPTY = UART0_STATUS_TX_READY | UART0_STATUS_TX_EMPTY
UNMAPPED_ADDR_PROBE = 0xE       # Valid 4-bit offset outside {0x0, 0x4, 0x8, 0xC}
CDC_STAGES = 2
GLITCH_LOW_NS = 120             # 24% of a 500 ns 2 Mbps bit (< 50% midpoint)
IDLE_BIT = 1
START_BIT = 0
STOP_BIT = 1
DATA_BITS_PER_FRAME = 8
FRAME_TOTAL_BITS = 10
PRNG_SEED = 0x55AA_1234
TEST_BYTE_A = 0x41              # ASCII 'A' (0b0100_0001)
TEST_BYTE_ALT_55 = 0x55
TEST_BYTE_ALT_AA = 0xAA
TEST_BYTE_ZERO = 0x00
TEST_BYTE_FF = 0xFF
TEST_ORACLE_RX_1 = 0x5A
TEST_ORACLE_RX_2 = 0xC3
RX_BASE_OFFSET = 0x10
DUPLEX_RANDOM_COUNT = 6
POISON_STATUS_WORD = 0xDEAD_BEEF
SIMULTANEOUS_NEW_BYTE = 0xE7


def _init_inputs(dut: Any) -> None:
    """Initialize all `uart_tb_top` inputs to safe idle/reset-inactive levels."""
    dut.ds_rst_n.value = 1
    dut.ds_in.value = 1
    dut.rb_ext_rst_n.value = 1
    dut.uart_rst_n.value = 1
    dut.uart_bus_valid.value = 0
    dut.uart_bus_we.value = 0
    dut.uart_bus_addr.value = 0
    dut.uart_bus_wdata.value = 0
    dut.uart_rx_pin.value = IDLE_BIT
    dut.echo_rst_n_async.value = 1
    dut.echo_uart_rx.value = IDLE_BIT


async def _start_clocks(dut: Any) -> None:
    """Launch 50 MHz system clock and 27 MHz echo-wrapper clock plus reset."""
    _init_inputs(dut)
    Clock(dut.clk, SYS_CLK_PERIOD_NS, unit="ns").start()
    Clock(dut.echo_clk, ECHO_CLK_PERIOD_NS, unit="ns").start()
    dut.ds_rst_n.value = 0
    dut.rb_ext_rst_n.value = 0
    dut.uart_rst_n.value = 0
    dut.echo_rst_n_async.value = 0
    for _ in range(RESET_HOLD_CYCLES):
        await RisingEdge(dut.clk)
    await Timer(PROP_SETTLE_NS, unit="ns")
    dut.ds_rst_n.value = 1
    dut.rb_ext_rst_n.value = 1
    dut.uart_rst_n.value = 1
    dut.echo_rst_n_async.value = 1
    for _ in range(RESET_HOLD_CYCLES):
        await RisingEdge(dut.clk)
    await Timer(PROP_SETTLE_NS, unit="ns")


async def _mmio_write(dut: Any, addr: int, val: int) -> None:
    """Execute one single-cycle MMIO write aligned to `FallingEdge(dut.clk)`."""
    await FallingEdge(dut.clk)
    dut.uart_bus_valid.value = 1
    dut.uart_bus_we.value = 1
    dut.uart_bus_addr.value = addr
    dut.uart_bus_wdata.value = val & MASK32
    await RisingEdge(dut.clk)
    await Timer(PROP_SETTLE_NS, unit="ns")
    dut.uart_bus_valid.value = 0
    dut.uart_bus_we.value = 0


async def _mmio_read(dut: Any, addr: int) -> int:
    """Execute one single-cycle MMIO read aligned to `FallingEdge(dut.clk)`."""
    await FallingEdge(dut.clk)
    dut.uart_bus_valid.value = 1
    dut.uart_bus_we.value = 0
    dut.uart_bus_addr.value = addr
    await Timer(PROP_SETTLE_NS, unit="ns")
    val = int(dut.uart_bus_rdata.value)
    await RisingEdge(dut.clk)
    await Timer(PROP_SETTLE_NS, unit="ns")
    dut.uart_bus_valid.value = 0
    return val


async def _drive_rx_frame(
    rx_sig: Any,
    byte_val: int,
    bit_ns: float,
    *,
    stop_bit: int = STOP_BIT,
) -> None:
    """Drive one 8N1 serial frame LSB-first onto `rx_sig` with configurable bit time."""
    rx_sig.value = START_BIT
    await Timer(int(round(bit_ns)), unit="ns")
    for bit_idx in range(DATA_BITS_PER_FRAME):
        rx_sig.value = (byte_val >> bit_idx) & 1
        await Timer(int(round(bit_ns)), unit="ns")
    rx_sig.value = stop_bit
    await Timer(int(round(bit_ns)), unit="ns")


async def _sample_tx_frame(
    tx_sig: Any,
    bit_ns: float,
    timeout_ns: int = TX_SAMPLE_TIMEOUT_NS,
) -> int:
    """Wait for a TX start bit edge on `tx_sig` and sample one 8N1 byte LSB-first."""
    elapsed = 0
    poll_step_ns = max(TX_POLL_MIN_STEP_NS, int(bit_ns // TX_POLL_DIVISOR))
    while int(tx_sig.value) == IDLE_BIT:
        await Timer(poll_step_ns, unit="ns")
        elapsed += poll_step_ns
        assert elapsed < timeout_ns, f"Timed out waiting for TX start bit after {timeout_ns} ns"

    # Advance to center of Start bit (0.5 * T_bit), verify low, then sample D0..D7 + Stop.
    await Timer(int(round(bit_ns * 0.5)), unit="ns")
    assert int(tx_sig.value) == START_BIT, "TX start bit was not low at mid-bit"
    byte_out = 0
    for bit_idx in range(DATA_BITS_PER_FRAME):
        await Timer(int(round(bit_ns)), unit="ns")
        byte_out |= (int(tx_sig.value) & 1) << bit_idx
    await Timer(int(round(bit_ns)), unit="ns")
    assert int(tx_sig.value) == STOP_BIT, "TX stop bit was not high at mid-bit"
    return byte_out


async def _collect_tx_frames(tx_sig: Any, bit_ns: float, count: int) -> list[int]:
    """Capture `count` sequential 8N1 frames from `tx_sig` into a byte list."""
    frames: list[int] = []
    for _ in range(count):
        frames.append(await _sample_tx_frame(tx_sig, bit_ns))
    return frames


async def _watch_pulse(clk: Any, sig: Any, cycles: int) -> bool:
    """Return True if 1-bit `sig` asserts high after any of the next `cycles` rising edges."""
    seen = False
    for _ in range(cycles):
        await RisingEdge(clk)
        await Timer(PROP_SETTLE_NS, unit="ns")
        if int(sig.value) == 1:
            seen = True
    return seen


@cocotb.test()
async def test_cdc_sync_latency_and_reset_bridge(dut: Any) -> None:
    """Verify 2-FF CDC pipeline latency and non-vacuous async-assert / sync-deassert reset."""
    await _start_clocks(dut)
    assert int(dut.ds_out.value) == 1
    assert int(dut.rb_sync_rst_n.value) == 1

    # Drive `ds_in = 0` through `CDC_STAGES` edges so async reset tests a real 0 -> 1 jump.
    dut.ds_in.value = 0
    for _ in range(CDC_STAGES):
        await RisingEdge(dut.clk)
    await Timer(PROP_SETTLE_NS, unit="ns")
    assert int(dut.ds_out.value) == 0

    # Asynchronous reset asserts immediately without waiting for `posedge clk`.
    dut.ds_rst_n.value = 0
    dut.rb_ext_rst_n.value = 0
    await Timer(PROP_SETTLE_NS, unit="ns")
    assert int(dut.ds_out.value) == 1
    assert int(dut.rb_sync_rst_n.value) == 0

    # Release reset mid-cycle with ds_in back at 1; reset bridge must stay 0 until 2nd rising edge.
    dut.ds_in.value = 1
    dut.ds_rst_n.value = 1
    dut.rb_ext_rst_n.value = 1
    await Timer(PROP_SETTLE_NS, unit="ns")
    assert int(dut.rb_sync_rst_n.value) == 0

    await RisingEdge(dut.clk)
    await Timer(PROP_SETTLE_NS, unit="ns")
    assert int(dut.rb_sync_rst_n.value) == 0

    await RisingEdge(dut.clk)
    await Timer(PROP_SETTLE_NS, unit="ns")
    assert int(dut.rb_sync_rst_n.value) == 1

    # Verify exact 2-cycle latency across `u_data_sync` on 1 -> 0 -> 1 transitions.
    dut.ds_in.value = 0
    await Timer(PROP_SETTLE_NS, unit="ns")
    assert int(dut.ds_out.value) == 1
    await RisingEdge(dut.clk)
    await Timer(PROP_SETTLE_NS, unit="ns")
    assert int(dut.ds_out.value) == 1
    await RisingEdge(dut.clk)
    await Timer(PROP_SETTLE_NS, unit="ns")
    assert int(dut.ds_out.value) == 0

    dut.ds_in.value = 1
    for _ in range(CDC_STAGES):
        await RisingEdge(dut.clk)
    await Timer(PROP_SETTLE_NS, unit="ns")
    assert int(dut.ds_out.value) == 1


@cocotb.test()
async def test_uart_mmio_reset_and_oracle_parity(dut: Any) -> None:
    """Verify reset defaults, unmapped offsets, BAUDDIV=1 clamp floor, and Oracle parity."""
    await _start_clocks(dut)
    oracle = Oracle()

    assert int(dut.uart_bus_ready.value) == 1
    assert int(dut.uart_tx_pin.value) == IDLE_BIT
    assert await _mmio_read(dut, UART0_STATUS) == oracle.read_u32(UART0_BASE + UART0_STATUS)
    assert await _mmio_read(dut, UART0_BAUDDIV) == oracle.read_u32(UART0_BASE + UART0_BAUDDIV)
    assert await _mmio_read(dut, UART0_TXDATA) == oracle.read_u32(UART0_BASE + UART0_TXDATA)
    assert await _mmio_read(dut, UART0_RXDATA) == oracle.read_u32(UART0_BASE + UART0_RXDATA)
    assert await _mmio_read(dut, UNMAPPED_ADDR_PROBE) == 0

    # Read-only STATUS, RXDATA, and unmapped offsets ignore writes; BAUDDIV=0 clamps to 1.
    await _mmio_write(dut, UART0_STATUS, POISON_STATUS_WORD)
    await _mmio_write(dut, UART0_RXDATA, POISON_STATUS_WORD)
    await _mmio_write(dut, UNMAPPED_ADDR_PROBE, POISON_STATUS_WORD)
    oracle.write_u32(UART0_BASE + UART0_STATUS, POISON_STATUS_WORD)
    assert await _mmio_read(dut, UART0_STATUS) == STATUS_IDLE_EMPTY
    assert await _mmio_read(dut, UART0_BAUDDIV) == SYS_DEFAULT_BAUDDIV

    await _mmio_write(dut, UART0_BAUDDIV, 0)
    oracle.write_u32(UART0_BASE + UART0_BAUDDIV, 0)
    assert await _mmio_read(dut, UART0_BAUDDIV) == 1
    assert await _mmio_read(dut, UART0_BAUDDIV) == oracle.read_u32(UART0_BASE + UART0_BAUDDIV)

    # With BAUDDIV=1 readback, TX and RX both operate cleanly at the internal >= 16-cycle floor.
    tx_floor = cocotb.start_soon(_sample_tx_frame(dut.uart_tx_pin, SYS_BIT_FAST_NS))
    await _mmio_write(dut, UART0_TXDATA, TEST_BYTE_A)
    assert await tx_floor == TEST_BYTE_A
    await _drive_rx_frame(dut.uart_rx_pin, TEST_BYTE_ALT_55, SYS_BIT_FAST_NS)
    await Timer(SYS_BIT_FAST_NS, unit="ns")
    assert await _mmio_read(dut, UART0_RXDATA) == TEST_BYTE_ALT_55

    # Push two RX bytes at 2 Mbps and verify destructive FIFO pop parity with Oracle.
    await _mmio_write(dut, UART0_BAUDDIV, BAUDDIV_2MBPS)
    oracle.write_u32(UART0_BASE + UART0_BAUDDIV, BAUDDIV_2MBPS)
    assert await _mmio_read(dut, UART0_BAUDDIV) == oracle.read_u32(UART0_BASE + UART0_BAUDDIV)
    oracle.push_uart_rx(bytes([TEST_ORACLE_RX_1, TEST_ORACLE_RX_2]))
    await _drive_rx_frame(dut.uart_rx_pin, TEST_ORACLE_RX_1, SYS_BIT_2MBPS_NS)
    await _drive_rx_frame(dut.uart_rx_pin, TEST_ORACLE_RX_2, SYS_BIT_2MBPS_NS)
    await Timer(SYS_BIT_2MBPS_NS, unit="ns")

    assert await _mmio_read(dut, UART0_STATUS) == oracle.read_u32(UART0_BASE + UART0_STATUS)
    assert await _mmio_read(dut, UART0_RXDATA) == oracle.read_u32(UART0_BASE + UART0_RXDATA)
    assert await _mmio_read(dut, UART0_RXDATA) == oracle.read_u32(UART0_BASE + UART0_RXDATA)
    assert await _mmio_read(dut, UART0_STATUS) == oracle.read_u32(UART0_BASE + UART0_STATUS)


@cocotb.test()
async def test_uart_tx_rx_115200_and_2mbps(dut: Any) -> None:
    """Verify full 8N1 TX waveform timing and RX capture at 115,200 baud and 2,000,000 baud."""
    await _start_clocks(dut)

    # Default 115,200 baud (`bauddiv = 434`): transmit and receive `'A'` (`0x41`).
    tx_task = cocotb.start_soon(_sample_tx_frame(dut.uart_tx_pin, SYS_BIT_115K_NS))
    await _mmio_write(dut, UART0_TXDATA, TEST_BYTE_A)
    await RisingEdge(dut.clk)
    await RisingEdge(dut.clk)
    mid_tx_status = await _mmio_read(dut, UART0_STATUS)
    assert (mid_tx_status & (UART0_STATUS_TX_READY | UART0_STATUS_TX_EMPTY)) == UART0_STATUS_TX_READY
    assert await tx_task == TEST_BYTE_A

    await _drive_rx_frame(dut.uart_rx_pin, TEST_BYTE_A, SYS_BIT_115K_NS)
    await Timer(SYS_BIT_115K_NS, unit="ns")
    assert await _mmio_read(dut, UART0_RXDATA) == TEST_BYTE_A

    # Switch to 2,000,000 baud (`bauddiv = 25`) and verify corner bit patterns.
    await _mmio_write(dut, UART0_BAUDDIV, BAUDDIV_2MBPS)
    for pattern in (TEST_BYTE_ZERO, TEST_BYTE_ALT_55, TEST_BYTE_ALT_AA, TEST_BYTE_FF):
        tx_fast = cocotb.start_soon(_sample_tx_frame(dut.uart_tx_pin, SYS_BIT_2MBPS_NS))
        await _mmio_write(dut, UART0_TXDATA, pattern)
        assert await tx_fast == pattern
        await _drive_rx_frame(dut.uart_rx_pin, pattern, SYS_BIT_2MBPS_NS)
        await Timer(SYS_BIT_2MBPS_NS, unit="ns")
        assert await _mmio_read(dut, UART0_RXDATA) == pattern


@cocotb.test()
async def test_uart_clock_drift_and_glitch_rejection(dut: Any) -> None:
    """Verify +/-3.5% drift tolerance, sub-half-bit glitch rejection, and framing-error recovery."""
    await _start_clocks(dut)
    await _mmio_write(dut, UART0_BAUDDIV, BAUDDIV_2MBPS)

    # Back-to-back zero-idle frames at -3.5% and +3.5% remote baud rates.
    for factor in (DRIFT_NEG_FACTOR, DRIFT_POS_FACTOR):
        drifted_bit_ns = SYS_BIT_2MBPS_NS / factor
        await _drive_rx_frame(dut.uart_rx_pin, TEST_BYTE_ALT_55, drifted_bit_ns)
        await _drive_rx_frame(dut.uart_rx_pin, TEST_BYTE_ALT_AA, drifted_bit_ns)
        await Timer(SYS_BIT_2MBPS_NS, unit="ns")
        assert await _mmio_read(dut, UART0_RXDATA) == TEST_BYTE_ALT_55
        assert await _mmio_read(dut, UART0_RXDATA) == TEST_BYTE_ALT_AA

    # Sub-half-bit low glitch must not push a spurious byte across a full 10-bit frame window.
    dut.uart_rx_pin.value = START_BIT
    await Timer(GLITCH_LOW_NS, unit="ns")
    dut.uart_rx_pin.value = IDLE_BIT
    await Timer(SYS_BIT_2MBPS_NS * (FRAME_TOTAL_BITS + 1), unit="ns")
    assert (await _mmio_read(dut, UART0_STATUS) & UART0_STATUS_RX_VALID) == 0

    # Framing error (stop_bit = 0) must assert `rx_frame_err`, drop corrupt byte, and recover.
    watch_cycles = FRAME_TOTAL_BITS * BAUDDIV_2MBPS + RX_SYNC_MARGIN_CYCLES
    watcher = cocotb.start_soon(_watch_pulse(dut.clk, dut.uart_rx_frame_err, watch_cycles))
    await _drive_rx_frame(dut.uart_rx_pin, TEST_BYTE_ALT_55, SYS_BIT_2MBPS_NS, stop_bit=0)
    dut.uart_rx_pin.value = IDLE_BIT
    assert await watcher is True
    assert (await _mmio_read(dut, UART0_STATUS) & UART0_STATUS_RX_VALID) == 0

    await _drive_rx_frame(dut.uart_rx_pin, TEST_BYTE_A, SYS_BIT_2MBPS_NS)
    await Timer(SYS_BIT_2MBPS_NS, unit="ns")
    assert await _mmio_read(dut, UART0_RXDATA) == TEST_BYTE_A


@cocotb.test()
async def test_uart_tx_rx_fifo_and_overrun(dut: Any) -> None:
    """Verify 16-byte TX/RX FIFO limits, overflow drop, RX overrun, and mid-flight reset."""
    await _start_clocks(dut)
    await _mmio_write(dut, UART0_BAUDDIV, BAUDDIV_FAST_SIM)

    # Sample TX asynchronously while pushing 18 bytes (1 popped + 16 queued + 1 dropped).
    tx_collector = cocotb.start_soon(_collect_tx_frames(dut.uart_tx_pin, SYS_BIT_FAST_NS, FIFO_DEPTH + 1))
    for idx in range(FIFO_DEPTH + 1):
        await _mmio_write(dut, UART0_TXDATA, idx & BYTE_MASK)
    full_status = await _mmio_read(dut, UART0_STATUS)
    assert (full_status & UART0_STATUS_TX_READY) == 0
    assert (full_status & UART0_STATUS_TX_EMPTY) == 0
    await _mmio_write(dut, UART0_TXDATA, TEST_BYTE_FF)
    assert await tx_collector == list(range(FIFO_DEPTH + 1))

    await Timer(SYS_BIT_FAST_NS * 2, unit="ns")
    assert (await _mmio_read(dut, UART0_STATUS) & UART0_STATUS_TX_EMPTY) == UART0_STATUS_TX_EMPTY

    # Fill RX FIFO to 16 bytes, then push a 17th byte to assert `rx_overrun` cleanly.
    for idx in range(FIFO_DEPTH):
        await _drive_rx_frame(dut.uart_rx_pin, (RX_BASE_OFFSET + idx) & BYTE_MASK, SYS_BIT_FAST_NS)
    await Timer(SYS_BIT_FAST_NS, unit="ns")

    watch_cycles = FRAME_TOTAL_BITS * BAUDDIV_FAST_SIM + RX_SYNC_MARGIN_CYCLES
    ovr_watch = cocotb.start_soon(_watch_pulse(dut.clk, dut.uart_rx_overrun, watch_cycles))
    await _drive_rx_frame(dut.uart_rx_pin, TEST_BYTE_FF, SYS_BIT_FAST_NS)
    assert await ovr_watch is True

    for idx in range(FIFO_DEPTH):
        assert await _mmio_read(dut, UART0_RXDATA) == (RX_BASE_OFFSET + idx) & BYTE_MASK
    assert (await _mmio_read(dut, UART0_STATUS) & UART0_STATUS_RX_VALID) == 0

    # Assert reset while TX line is actively low (`0x00` frame) to verify non-vacuous `0 -> 1` reset.
    await _drive_rx_frame(dut.uart_rx_pin, TEST_BYTE_A, SYS_BIT_FAST_NS)
    await _mmio_write(dut, UART0_TXDATA, TEST_BYTE_ZERO)
    await _mmio_write(dut, UART0_TXDATA, TEST_BYTE_ALT_AA)
    await Timer(SYS_BIT_FAST_NS // 2, unit="ns")
    assert int(dut.uart_tx_pin.value) == START_BIT
    dut.uart_rst_n.value = 0
    await Timer(PROP_SETTLE_NS, unit="ns")
    assert int(dut.uart_tx_pin.value) == IDLE_BIT
    for _ in range(RESET_HOLD_CYCLES):
        await RisingEdge(dut.clk)
    dut.uart_rst_n.value = 1
    await Timer(PROP_SETTLE_NS, unit="ns")
    assert await _mmio_read(dut, UART0_STATUS) == STATUS_IDLE_EMPTY
    assert await _mmio_read(dut, UART0_BAUDDIV) == SYS_DEFAULT_BAUDDIV

    await _mmio_write(dut, UART0_BAUDDIV, BAUDDIV_2MBPS)
    post_tx = cocotb.start_soon(_sample_tx_frame(dut.uart_tx_pin, SYS_BIT_2MBPS_NS))
    await _mmio_write(dut, UART0_TXDATA, TEST_BYTE_A)
    assert await post_tx == TEST_BYTE_A
    await _drive_rx_frame(dut.uart_rx_pin, TEST_BYTE_ALT_AA, SYS_BIT_2MBPS_NS)
    await Timer(SYS_BIT_2MBPS_NS, unit="ns")
    assert await _mmio_read(dut, UART0_RXDATA) == TEST_BYTE_ALT_AA


@cocotb.test()
async def test_uart_rx_simultaneous_push_pop_when_full(dut: Any) -> None:
    """Verify simultaneous RX push and MMIO pop when FIFO is full preserves count without overrun."""
    await _start_clocks(dut)
    await _mmio_write(dut, UART0_BAUDDIV, BAUDDIV_FAST_SIM)

    for idx in range(FIFO_DEPTH):
        await _drive_rx_frame(dut.uart_rx_pin, (RX_BASE_OFFSET + idx) & BYTE_MASK, SYS_BIT_FAST_NS)
    await Timer(SYS_BIT_FAST_NS, unit="ns")

    # Send 17th byte and pop byte 0 on the exact cycle `rx_push_valid` is active at `posedge clk`.
    rx_job = cocotb.start_soon(_drive_rx_frame(dut.uart_rx_pin, SIMULTANEOUS_NEW_BYTE, SYS_BIT_FAST_NS))
    popped_head = None
    for _ in range(FRAME_TOTAL_BITS * BAUDDIV_FAST_SIM + RX_SYNC_MARGIN_CYCLES):
        await RisingEdge(dut.clk)
        await Timer(PROP_SETTLE_NS, unit="ns")
        if int(dut.u_uart.rx_push_valid.value) == 1:
            popped_head = await _mmio_read(dut, UART0_RXDATA)
            assert int(dut.uart_rx_overrun.value) == 0
            break
    await rx_job
    assert popped_head == RX_BASE_OFFSET

    # Remaining 15 original bytes plus the newly pushed 17th byte must read in exact FIFO order.
    for idx in range(1, FIFO_DEPTH):
        assert await _mmio_read(dut, UART0_RXDATA) == (RX_BASE_OFFSET + idx) & BYTE_MASK
    assert await _mmio_read(dut, UART0_RXDATA) == SIMULTANEOUS_NEW_BYTE
    assert (await _mmio_read(dut, UART0_STATUS) & UART0_STATUS_RX_VALID) == 0


@cocotb.test()
async def test_uart_full_duplex_2mbps(dut: Any) -> None:
    """Verify simultaneous full-duplex TX and RX streams at 2,000,000 baud."""
    await _start_clocks(dut)
    await _mmio_write(dut, UART0_BAUDDIV, BAUDDIV_2MBPS)
    rng = random.Random(PRNG_SEED)
    tx_bytes = [rng.randrange(0, BYTE_CARDINALITY) for _ in range(DUPLEX_RANDOM_COUNT)]
    rx_bytes = [rng.randrange(0, BYTE_CARDINALITY) for _ in range(DUPLEX_RANDOM_COUNT)]

    tx_collector = cocotb.start_soon(_collect_tx_frames(dut.uart_tx_pin, SYS_BIT_2MBPS_NS, DUPLEX_RANDOM_COUNT))

    async def _rx_stream() -> None:
        """Drive randomized RX frames sequentially onto `uart_rx_pin`."""
        for b in rx_bytes:
            await _drive_rx_frame(dut.uart_rx_pin, b, SYS_BIT_2MBPS_NS)

    rx_job = cocotb.start_soon(_rx_stream())
    for b in tx_bytes:
        await _mmio_write(dut, UART0_TXDATA, b)
    await rx_job
    await Timer(SYS_BIT_2MBPS_NS, unit="ns")

    assert await tx_collector == tx_bytes
    for exp_rx in rx_bytes:
        assert await _mmio_read(dut, UART0_RXDATA) == exp_rx
    assert (await _mmio_read(dut, UART0_STATUS) & UART0_STATUS_RX_VALID) == 0


@cocotb.test()
async def test_uart_echo_top_27mhz_loopback(dut: Any) -> None:
    """Verify 27 MHz `uart_echo_top` echoes bytes, toggles `led_tx_active`, and latches/clears `led_rx_err`."""
    await _start_clocks(dut)
    assert int(dut.echo_uart_tx.value) == IDLE_BIT
    assert int(dut.echo_led_tx_act.value) == 0
    assert int(dut.echo_led_rx_err.value) == 0

    for byte_val in b"APEX":
        rx_echo = cocotb.start_soon(
            _sample_tx_frame(dut.echo_uart_tx, ECHO_BIT_NS, timeout_ns=ECHO_FRAME_TIMEOUT_NS)
        )
        await _drive_rx_frame(dut.echo_uart_rx, byte_val, ECHO_BIT_NS)
        assert int(dut.echo_led_tx_act.value) == 1
        assert await rx_echo == byte_val

    await Timer(ECHO_BIT_NS, unit="ns")
    assert int(dut.echo_led_tx_act.value) == 0
    assert int(dut.echo_led_rx_err.value) == 0

    # Framing error on echo wrapper latches sticky `led_rx_err` until async reset clears it.
    await _drive_rx_frame(dut.echo_uart_rx, TEST_BYTE_ALT_55, ECHO_BIT_NS, stop_bit=0)
    dut.echo_uart_rx.value = IDLE_BIT
    await Timer(ECHO_BIT_NS, unit="ns")
    assert int(dut.echo_led_rx_err.value) == 1

    dut.echo_rst_n_async.value = 0
    await Timer(PROP_SETTLE_NS, unit="ns")
    assert int(dut.echo_led_rx_err.value) == 0
