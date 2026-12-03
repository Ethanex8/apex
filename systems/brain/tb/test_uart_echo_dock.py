"""Cocotb + Verilator hardware testbench for Tang Primer 20K `uart_echo_dock.sv`.

Purpose:
  Verify the pin-adapted `uart_echo_dock` FPGA top-level wrapper at its native
  27 MHz oscillator and 115,200-baud rate: active-low Dock LED inversion
  (`led_tx_active_n`, `led_rx_err_n`), 3.3 V PMOD0 logic-analyzer probe mirroring
  (`probe_rx`, `probe_tx`, `probe_tx_active`, `probe_rx_err`), multi-byte echo
  covering `0x00`/`0xFF` boundaries, framing-error TX suppression and stickiness,
  and full `S0` (`rst_n_async`) reset recovery into working loopback.

Usage:
  source .tools/env.sh
  make -C systems/brain/tb MODULE=test_uart_echo_dock

Invariants:
  - Active-low Dock LEDs sit at `1` (off) when idle and assert `0` (on) during
    transmission (`led_tx_active_n`) or latched RX errors (`led_rx_err_n`).
  - PMOD0 probe outputs track `uart_rx`, `uart_tx`, `!led_tx_active_n`, and
    `!led_rx_err_n` cleanly with zero state-machine overhead.
  - Framing errors suppress TX echo and latch `led_rx_err_n == 0` stickily
    across subsequent valid frames until `rst_n_async` pulses low.
"""

from __future__ import annotations

from typing import Any

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer

ECHO_CLK_PERIOD_NS = 37            # ~27.03 MHz Tang Primer 20K Dock clock period (ns)
ECHO_BIT_NS = 8_681                # 1 / 115_200 s in nanoseconds (~8.68 us)
ECHO_FRAME_TIMEOUT_NS = 400_000    # >= 2-frame RX+TX turnaround budget at 115,200 baud
ERROR_SILENCE_POLLS = 400          # Poll UART TX over ~20 bit periods (173.6 us) to verify no echo on error
PROP_SETTLE_NS = 1                 # Combinational/pad settle wait after signal edges
RESET_HOLD_CYCLES = 4
TX_POLL_STEP_NS = 434              # 20x oversampling of 8,681 ns bit time when polling TX start
BYTE_MASK = 0xFF
IDLE_BIT = 1
START_BIT = 0
STOP_BIT = 1
DATA_BITS_PER_FRAME = 8
FRAMING_ERR_BYTE = 0x55
POST_ERROR_VALID_BYTE = 0x41       # ASCII 'A' proving error stays sticky across valid echo
POST_RESET_BYTE = 0xA5             # Alternating pattern proving full echo recovery after S0
ECHO_PAYLOAD = (0x00, 0x4F, 0x4B, 0xFF)


async def _drive_rx_frame(
    rx_sig: Any, byte_val: int, bit_ns: int, *, stop_bit: int = STOP_BIT
) -> None:
    """Transmit one 8N1 UART frame (`Start + 8 LSB-first data + Stop`) onto `rx_sig`."""
    if not 0 <= byte_val <= BYTE_MASK:
        raise ValueError(f"byte_val must be 0..255, got {byte_val}")
    if bit_ns <= 0:
        raise ValueError(f"bit_ns must be > 0, got {bit_ns}")
    if stop_bit not in (0, 1):
        raise ValueError(f"stop_bit must be 0 or 1, got {stop_bit}")

    rx_sig.value = START_BIT
    await Timer(bit_ns, unit="ns")
    for bit_idx in range(DATA_BITS_PER_FRAME):
        rx_sig.value = (byte_val >> bit_idx) & 1
        await Timer(bit_ns, unit="ns")
    rx_sig.value = stop_bit
    await Timer(bit_ns, unit="ns")


async def _sample_tx_frame(tx_sig: Any, bit_ns: int, timeout_ns: int) -> int:
    """Wait for a falling Start edge on `tx_sig` and decode one 8N1 byte."""
    if bit_ns <= 0 or timeout_ns <= 0:
        raise ValueError(f"bit_ns and timeout_ns must be > 0, got {bit_ns}, {timeout_ns}")

    elapsed = 0
    while int(tx_sig.value) != START_BIT:
        if elapsed >= timeout_ns:
            raise TimeoutError(f"Timed out waiting for UART TX start bit after {timeout_ns} ns")
        await Timer(TX_POLL_STEP_NS, unit="ns")
        elapsed += TX_POLL_STEP_NS

    # Jump to midpoint of Start bit (0.5T), verify Start=0, then step 1.0T per bit center.
    await Timer(bit_ns // 2, unit="ns")
    assert int(tx_sig.value) == START_BIT
    byte_val = 0
    for bit_idx in range(DATA_BITS_PER_FRAME):
        await Timer(bit_ns, unit="ns")
        byte_val |= (int(tx_sig.value) & 1) << bit_idx
    await Timer(bit_ns, unit="ns")
    assert int(tx_sig.value) == STOP_BIT
    return byte_val


def _assert_idle_outputs(dut: Any) -> None:
    """Assert idle TX line, off active-low Dock LEDs, and idle PMOD0 probe mirrors."""
    assert int(dut.uart_tx.value) == IDLE_BIT
    assert int(dut.led_tx_active_n.value) == 1
    assert int(dut.led_rx_err_n.value) == 1
    assert int(dut.probe_rx.value) == IDLE_BIT
    assert int(dut.probe_tx.value) == IDLE_BIT
    assert int(dut.probe_tx_active.value) == 0
    assert int(dut.probe_rx_err.value) == 0


async def _assert_echo_byte(dut: Any, byte_val: int, *, expect_err_n: int = 1) -> None:
    """Drive `byte_val` onto `uart_rx`, verify probe/LED tracking, and decode echoed TX."""
    rx_echo = cocotb.start_soon(
        _sample_tx_frame(dut.uart_tx, ECHO_BIT_NS, ECHO_FRAME_TIMEOUT_NS)
    )
    # Drive Start bit briefly first to verify `probe_rx` tracks `uart_rx` low immediately.
    dut.uart_rx.value = START_BIT
    await Timer(PROP_SETTLE_NS, unit="ns")
    assert int(dut.probe_rx.value) == START_BIT
    await Timer(ECHO_BIT_NS - PROP_SETTLE_NS, unit="ns")
    for bit_idx in range(DATA_BITS_PER_FRAME):
        dut.uart_rx.value = (byte_val >> bit_idx) & 1
        await Timer(ECHO_BIT_NS, unit="ns")
    dut.uart_rx.value = STOP_BIT
    await Timer(ECHO_BIT_NS, unit="ns")

    assert int(dut.led_tx_active_n.value) == 0
    assert int(dut.probe_tx_active.value) == 1
    assert int(dut.probe_tx.value) == int(dut.uart_tx.value)
    assert int(dut.led_rx_err_n.value) == expect_err_n
    assert await rx_echo == byte_val

    # `_sample_tx_frame` returns at the Stop-bit midpoint (0.5T); wait 1T so Stop completes and TX goes idle.
    await Timer(ECHO_BIT_NS, unit="ns")
    assert int(dut.led_tx_active_n.value) == 1
    assert int(dut.probe_tx_active.value) == 0


async def _reset_dock(dut: Any) -> None:
    """Start 27 MHz Dock clock, hold active-low `S0` reset, and release cleanly."""
    dut.rst_n_async.value = 0
    dut.uart_rx.value = IDLE_BIT
    Clock(dut.clk, ECHO_CLK_PERIOD_NS, unit="ns").start()
    for _ in range(RESET_HOLD_CYCLES):
        await RisingEdge(dut.clk)
    dut.rst_n_async.value = 1
    for _ in range(RESET_HOLD_CYCLES):
        await RisingEdge(dut.clk)
    await Timer(PROP_SETTLE_NS, unit="ns")


@cocotb.test()
async def test_uart_echo_dock_leds_probes_and_loopback(dut: Any) -> None:
    """Verify idle polarity, boundary byte echo, sticky framing error, and S0 recovery."""
    await _reset_dock(dut)
    _assert_idle_outputs(dut)

    for byte_val in ECHO_PAYLOAD:
        await _assert_echo_byte(dut, byte_val)
    _assert_idle_outputs(dut)

    # Inject missing Stop bit: error latches sticky and suppresses any echoed TX frame.
    await _drive_rx_frame(dut.uart_rx, FRAMING_ERR_BYTE, ECHO_BIT_NS, stop_bit=0)
    dut.uart_rx.value = IDLE_BIT
    for _ in range(ERROR_SILENCE_POLLS):
        await Timer(TX_POLL_STEP_NS, unit="ns")
        assert int(dut.uart_tx.value) == IDLE_BIT
        assert int(dut.led_tx_active_n.value) == 1
        assert int(dut.probe_tx_active.value) == 0
    assert int(dut.led_rx_err_n.value) == 0
    assert int(dut.probe_rx_err.value) == 1

    # Subsequent valid frame echoes while error LED remains latched until S0 reset.
    await _assert_echo_byte(dut, POST_ERROR_VALID_BYTE, expect_err_n=0)
    assert int(dut.led_rx_err_n.value) == 0
    assert int(dut.probe_rx_err.value) == 1

    # Pressing S0 (`rst_n_async = 0`) clears error immediately; releasing restores full echo.
    dut.rst_n_async.value = 0
    await Timer(PROP_SETTLE_NS, unit="ns")
    assert int(dut.led_rx_err_n.value) == 1
    assert int(dut.probe_rx_err.value) == 0
    for _ in range(RESET_HOLD_CYCLES):
        await RisingEdge(dut.clk)
    dut.rst_n_async.value = 1
    for _ in range(RESET_HOLD_CYCLES):
        await RisingEdge(dut.clk)
    await Timer(PROP_SETTLE_NS, unit="ns")
    _assert_idle_outputs(dut)

    await _assert_echo_byte(dut, POST_RESET_BYTE)
    _assert_idle_outputs(dut)
