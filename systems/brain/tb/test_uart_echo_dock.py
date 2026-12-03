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
from uart_bfm import (
    ECHO_BIT_NS,
    ECHO_CLK_PERIOD_NS,
    ECHO_FRAME_TIMEOUT_NS,
    IDLE_BIT,
    PROP_SETTLE_NS,
    START_BIT,
    TX_POLL_DIVISOR,
    drive_rx_frame,
    sample_tx_frame,
)

ERROR_SILENCE_POLLS = 400          # Poll UART TX over ~20 bit periods (173.6 us) to verify no echo on error
RESET_HOLD_CYCLES = 4
TX_POLL_STEP_NS = ECHO_BIT_NS // TX_POLL_DIVISOR
FRAMING_ERR_BYTE = 0x55
POST_ERROR_VALID_BYTE = 0x41       # ASCII 'A' proving error stays sticky across valid echo
POST_RESET_BYTE = 0xA5             # Alternating pattern proving full echo recovery after S0
ECHO_PAYLOAD = (0x00, 0x4F, 0x4B, 0xFF)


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
        sample_tx_frame(dut.uart_tx, ECHO_BIT_NS, timeout_ns=ECHO_FRAME_TIMEOUT_NS)
    )

    def _check_rx_probe() -> None:
        """Confirm `probe_rx` tracks the falling Start edge immediately."""
        assert int(dut.probe_rx.value) == START_BIT

    await drive_rx_frame(
        dut.uart_rx,
        byte_val,
        ECHO_BIT_NS,
        on_start_settle=_check_rx_probe,
    )

    assert int(dut.led_tx_active_n.value) == 0
    assert int(dut.probe_tx_active.value) == 1
    assert int(dut.probe_tx.value) == int(dut.uart_tx.value)
    assert int(dut.led_rx_err_n.value) == expect_err_n
    assert await rx_echo == byte_val

    # `sample_tx_frame` returns at the Stop-bit midpoint (0.5T); wait 1T so Stop completes and TX goes idle.
    await Timer(ECHO_BIT_NS, unit="ns")
    assert int(dut.led_tx_active_n.value) == 1
    assert int(dut.probe_tx_active.value) == 0


async def _pulse_async_reset(dut: Any, *, start_clock: bool, check_cleared: bool = False) -> None:
    """Hold active-low `S0` reset across `RESET_HOLD_CYCLES` clocks and release cleanly."""
    dut.rst_n_async.value = 0
    dut.uart_rx.value = IDLE_BIT
    if start_clock:
        Clock(dut.clk, ECHO_CLK_PERIOD_NS, unit="ns").start()
    if check_cleared:
        await Timer(PROP_SETTLE_NS, unit="ns")
        assert int(dut.led_rx_err_n.value) == 1
        assert int(dut.probe_rx_err.value) == 0
    for _ in range(RESET_HOLD_CYCLES):
        await RisingEdge(dut.clk)
    dut.rst_n_async.value = 1
    for _ in range(RESET_HOLD_CYCLES):
        await RisingEdge(dut.clk)
    await Timer(PROP_SETTLE_NS, unit="ns")


@cocotb.test()
async def test_uart_echo_dock_leds_probes_and_loopback(dut: Any) -> None:
    """Verify idle polarity, boundary byte echo, sticky framing error, and S0 recovery."""
    await _pulse_async_reset(dut, start_clock=True)
    _assert_idle_outputs(dut)

    for byte_val in ECHO_PAYLOAD:
        await _assert_echo_byte(dut, byte_val)
    _assert_idle_outputs(dut)

    # Inject missing Stop bit: error latches sticky and suppresses any echoed TX frame.
    await drive_rx_frame(dut.uart_rx, FRAMING_ERR_BYTE, ECHO_BIT_NS, stop_bit=0)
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
    await _pulse_async_reset(dut, start_clock=False, check_cleared=True)
    _assert_idle_outputs(dut)

    await _assert_echo_byte(dut, POST_RESET_BYTE)
    _assert_idle_outputs(dut)
