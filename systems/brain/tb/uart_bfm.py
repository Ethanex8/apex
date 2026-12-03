"""Shared Cocotb 8N1 serial Bus Functional Model (BFM) for `uart` and `uart_echo_dock`.

Purpose:
  Provide one validated, uniform 8N1 UART frame driver (`drive_rx_frame`),
  receiver/sampler (`sample_tx_frame`, `collect_tx_frames`), pulse watcher
  (`watch_pulse`), and shared timing constants for all `brain` UART testbenches.

Usage:
  from uart_bfm import drive_rx_frame, sample_tx_frame, collect_tx_frames, watch_pulse

Invariants:
  - Validates byte range (`0..255`), positive counts/cycles/bit periods/timeouts,
    and stop bit (`0` or `1`) upfront with `ValueError`.
  - Raises `TimeoutError` uniformly when `sample_tx_frame` exceeds `timeout_ns`.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from cocotb.triggers import RisingEdge, Timer
from isa import BYTE_MASK

IDLE_BIT = 1
START_BIT = 0
STOP_BIT = 1
DATA_BITS_PER_FRAME = 8
FRAME_TOTAL_BITS = 10
PROP_SETTLE_NS = 1

ECHO_CLK_PERIOD_NS = 37            # ~27.03 MHz Tang Primer 20K onboard clock period (ns)
ECHO_BIT_NS = 8_681                # 1 / 115_200 s in nanoseconds (~8.68 us)
ECHO_FRAME_TIMEOUT_NS = 400_000    # >= 2-frame RX+TX turnaround budget at 27 MHz / 115,200 baud
TX_SAMPLE_TIMEOUT_NS = 250_000     # Upper bound waiting for TX start edge at 115,200 baud (~87 us/byte)
TX_POLL_MIN_STEP_NS = 5            # Minimum polling granularity when waiting for TX start bit
TX_POLL_DIVISOR = 20               # Sample TX idle line 20x per nominal bit time


async def drive_rx_frame(
    rx_sig: Any,
    byte_val: int,
    bit_ns: float,
    *,
    stop_bit: int = STOP_BIT,
    on_start_settle: Callable[[], Awaitable[None] | None] | None = None,
) -> None:
    """Transmit one 8N1 UART frame (`Start + 8 LSB-first data + Stop`) onto `rx_sig`."""
    if not 0 <= byte_val <= BYTE_MASK:
        raise ValueError(f"byte_val must be 0..{BYTE_MASK}, got {byte_val}")
    if bit_ns <= 0:
        raise ValueError(f"bit_ns must be > 0, got {bit_ns}")
    if stop_bit not in (0, 1):
        raise ValueError(f"stop_bit must be 0 or 1, got {stop_bit}")

    bit_ticks = int(round(bit_ns))
    if bit_ticks <= 0:
        raise ValueError(f"Rounded bit_ns must be >= 1 ns, got {bit_ns}")
    if on_start_settle is not None and bit_ticks <= PROP_SETTLE_NS:
        raise ValueError(f"bit_ns must exceed {PROP_SETTLE_NS} ns when using on_start_settle, got {bit_ns}")

    rx_sig.value = START_BIT
    if on_start_settle is not None:
        await Timer(PROP_SETTLE_NS, unit="ns")
        maybe_coro = on_start_settle()
        if maybe_coro is not None:
            await maybe_coro
        await Timer(bit_ticks - PROP_SETTLE_NS, unit="ns")
    else:
        await Timer(bit_ticks, unit="ns")

    for bit_idx in range(DATA_BITS_PER_FRAME):
        rx_sig.value = (byte_val >> bit_idx) & 1
        await Timer(bit_ticks, unit="ns")
    rx_sig.value = stop_bit
    await Timer(bit_ticks, unit="ns")


async def sample_tx_frame(
    tx_sig: Any,
    bit_ns: float,
    *,
    timeout_ns: int = TX_SAMPLE_TIMEOUT_NS,
) -> int:
    """Wait for a falling Start edge on `tx_sig` and sample one 8N1 byte LSB-first."""
    if bit_ns <= 0 or timeout_ns <= 0:
        raise ValueError(f"bit_ns and timeout_ns must be > 0, got {bit_ns}, {timeout_ns}")

    elapsed = 0
    poll_step_ns = max(TX_POLL_MIN_STEP_NS, int(bit_ns // TX_POLL_DIVISOR))
    while int(tx_sig.value) != START_BIT:
        if elapsed >= timeout_ns:
            raise TimeoutError(f"Timed out waiting for UART TX start bit after {timeout_ns} ns")
        await Timer(poll_step_ns, unit="ns")
        elapsed += poll_step_ns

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


async def collect_tx_frames(
    tx_sig: Any,
    bit_ns: float,
    count: int,
    *,
    timeout_ns: int = TX_SAMPLE_TIMEOUT_NS,
) -> list[int]:
    """Capture `count` sequential 8N1 frames from `tx_sig` into a byte list."""
    if count <= 0:
        raise ValueError(f"count must be > 0, got {count}")
    if bit_ns <= 0 or timeout_ns <= 0:
        raise ValueError(f"bit_ns and timeout_ns must be > 0, got {bit_ns}, {timeout_ns}")

    frames: list[int] = []
    for _ in range(count):
        frames.append(await sample_tx_frame(tx_sig, bit_ns, timeout_ns=timeout_ns))
    return frames


async def watch_pulse(
    clk: Any,
    sig: Any,
    cycles: int,
    *,
    settle_ns: int = PROP_SETTLE_NS,
) -> bool:
    """Return True if 1-bit `sig` asserts high after any of the next `cycles` rising edges."""
    if cycles <= 0 or settle_ns <= 0:
        raise ValueError(f"cycles and settle_ns must be > 0, got {cycles}, {settle_ns}")

    seen = False
    for _ in range(cycles):
        await RisingEdge(clk)
        await Timer(settle_ns, unit="ns")
        if int(sig.value) == 1:
            seen = True
    return seen
