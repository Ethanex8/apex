"""Shared test-assertion helpers and structured trap case definitions for `systems/brain/sim/` tests.

Purpose:
  Provide a single public `TrapCase` dataclass and `assert_insn_trap()` helper
  shared across `test_bus.py`, `test_csrs.py`, and `test_oracle.py` without
  duplicating trap-setup boilerplate or relying on 4-tuple rows.

Usage:
  from oracle_helpers import TrapCase, assert_insn_trap

Invariants:
  - Validates GPR preloads (`1 <= idx < 32`) and normalizes values with `u32()`.
  - Resets `cpu` to `BOOT_ROM_BASE`, executes one instruction, and verifies
    `not interrupt`, `next_pc == pc == mtvec`, `trap_cause`, `mcause`, `mepc`,
    `mtval`, `mstatus`, unmodified registers/accumulator, and `minstret == 0`.
"""

from __future__ import annotations

from dataclasses import dataclass

from bus import BOOT_ROM_BASE
from isa import MstatusBit, u32
from oracle import Oracle

NUM_GPRS = 32


@dataclass(frozen=True, slots=True)
class TrapCase:
    """Structured test vector for single-instruction synchronous trap checks."""

    insn: int                    # Raw 32-bit unsigned instruction word [31:0]
    base_val: int                # Unsigned 32-bit base register operand [31:0]
    expected_cause: int          # Expected RV32I `mcause` exception code (unsigned 31-bit)
    mtval_override: int | None = None  # Expected unsigned 32-bit `mtval` [31:0], or `insn` when None


def assert_insn_trap(
    cpu: Oracle,
    insn: int,
    expected_cause: int,
    *,
    regs: dict[int, int] | None = None,
    expected_mtval: int | None = None,
) -> None:
    """Reset `cpu` at `BOOT_ROM_BASE`, run `insn`, and verify trap CSRs and unchanged state."""
    cpu.reset(reset_pc=BOOT_ROM_BASE)
    normalized_regs: dict[int, int] = {}
    if regs:
        for idx, val in regs.items():
            if not 1 <= idx < NUM_GPRS:
                raise ValueError(f"Register preload index must be 1..31 (x0 is hardwired 0), got x{idx}")
            uval = u32(val)
            normalized_regs[idx] = uval
            cpu.regs[idx] = uval

    cpu.load_words(BOOT_ROM_BASE, [insn])
    tr = cpu.step()
    assert not tr.interrupt
    assert tr.trap_cause == expected_cause
    assert tr.next_pc == cpu.mtvec
    assert cpu.pc == cpu.mtvec
    assert cpu.mcause == expected_cause
    assert cpu.mepc == BOOT_ROM_BASE
    assert cpu.mtval == (insn if expected_mtval is None else expected_mtval)
    assert cpu.mstatus == MstatusBit.MPP_M
    assert cpu.mac_acc == 0
    for idx, uval in normalized_regs.items():
        assert cpu.regs[idx] == uval
    assert cpu.minstret == 0
