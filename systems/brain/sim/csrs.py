"""Machine-mode Control and Status Registers (CSRs), WARL rules, and trap controller.

Purpose:
  Encapsulate the 17 Machine-mode CSRs of the `brain` RV32IMX core, Write-Any/Read-Legal
  (WARL) bitmasks, live CLINT timer interrupt pending (`mip`) wiring, pre-fetch interrupt
  priority arbitration (`MEIP > MSIP > MTIP`), atomic `Zicsr` read-modify-write ops, and
  trap entry / `mret` privilege transitions.

Usage:
  from csrs import CsrBank
  csrs = CsrBank(clint)
  target_pc = csrs.take_trap(pc=0x0, cause=TrapCause.ECALL_M, tval=0, is_interrupt=False)

Invariants:
  - Writes to `misa` (`0x301`) or read-only ID registers (`0xF11..0xF14`) return `None` from
    `exec_zicsr()` so the caller raises an illegal-instruction trap before mutating `rd`.
  - Pre-fetch interrupt priority strictly follows RISC-V Privileged Spec ordering:
    Machine External (`MEIP`) > Machine Software (`MSIP`) > Machine Timer (`MTIP`).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import IntEnum

from bus import Clint
from isa import (
    INSN_SIZE_BYTES,
    MASK32,
    MISA_RV32IMX,
    MTVEC_MODE_MASK,
    WORD_ALIGN_MASK,
    Counter64,
    CsrAddr,
    IrqBit,
    MstatusBit,
    MtvecMode,
    SystemFunct3,
    TrapCause,
    u32,
)


# ---------------------------------------------------------------------------
# Zicsr Operation Decode Table & Access Outcome
# ---------------------------------------------------------------------------
class CsrWriteMode(IntEnum):
    """Read-modify-write behavior for the three RISC-V Zicsr register/immediate pairs."""

    RW = 1                    # Always write `src_val` (`csrrw` / `csrrwi`)
    RS = 2                    # Set bits (`old | src_val`); skip write if `rs1 == 0`
    RC = 3                    # Clear bits (`old & ~src_val`); skip write if `rs1 == 0`


@dataclass(frozen=True, slots=True)
class CsrOpSpec:
    """Decoded Zicsr operation mode and immediate-operand selector."""

    mode: CsrWriteMode
    is_imm: bool


_ZICSR_OPS: dict[int, CsrOpSpec] = {
    SystemFunct3.CSRRW: CsrOpSpec(CsrWriteMode.RW, is_imm=False),
    SystemFunct3.CSRRS: CsrOpSpec(CsrWriteMode.RS, is_imm=False),
    SystemFunct3.CSRRC: CsrOpSpec(CsrWriteMode.RC, is_imm=False),
    SystemFunct3.CSRRWI: CsrOpSpec(CsrWriteMode.RW, is_imm=True),
    SystemFunct3.CSRRSI: CsrOpSpec(CsrWriteMode.RS, is_imm=True),
    SystemFunct3.CSRRCI: CsrOpSpec(CsrWriteMode.RC, is_imm=True),
}


@dataclass(frozen=True, slots=True)
class CsrAccessResult:
    """Result of a legal Zicsr access: prior CSR value for `rd` and `minstret` guard flag.

    `rd_val` holds an unsigned 32-bit integer in `[0, 2^32 - 1]`. `suppress_minstret` is
    True when the instruction wrote `minstret` or `minstreth` so `Oracle.step()` skips
    its normal post-retire `+1` increment.
    """

    rd_val: int
    suppress_minstret: bool


# ---------------------------------------------------------------------------
# Machine-Mode CSR Bank & Trap Choreography
# ---------------------------------------------------------------------------
class CsrBank:
    """17 Machine-mode CSRs with WARL masking, Zicsr ops, and atomic trap/mret logic."""

    def __init__(self, clint: Clint) -> None:
        """Initialize Machine-mode CSR bank wired to `clint` for live `MTIP` sensing."""
        self._clint = clint
        self.mcycle_counter = Counter64(0)
        self.minstret_counter = Counter64(0)
        self.reset()

    @property
    def mcycle(self) -> int:
        """Return the 64-bit cycle counter value."""
        return self.mcycle_counter.value

    @mcycle.setter
    def mcycle(self, val: int) -> None:
        """Set the 64-bit cycle counter value (wrapped to 64 bits)."""
        self.mcycle_counter.reset(val)

    @property
    def minstret(self) -> int:
        """Return the 64-bit retired-instruction counter value."""
        return self.minstret_counter.value

    @minstret.setter
    def minstret(self, val: int) -> None:
        """Set the 64-bit retired-instruction counter value (wrapped to 64 bits)."""
        self.minstret_counter.reset(val)

    def reset(self) -> None:
        """Reset all CSRs and hardware performance counters to power-on state."""
        # Machine Previous Privilege (MPP) stays at Machine mode (0b11); global IRQ gate MIE = 0.
        self.mstatus: int = int(MstatusBit.MPP_M)
        self.misa: int = MISA_RV32IMX
        self.mie: int = 0
        self.mtvec: int = 0
        self.mscratch: int = 0
        self.mepc: int = 0
        self.mcause: int = 0
        self.mtval: int = 0
        # Software/External pending IRQ bits (MSIP/MEIP); timer pending (MTIP) is wired live.
        self.mip_sw_ext: int = 0
        self.mcycle_counter.reset(0)
        self.minstret_counter.reset(0)

    def live_mip(self) -> int:
        """Compute `mip`: software/external pending latches OR live CLINT `mtime >= mtimecmp`."""
        mtip = int(IrqBit.MTIE) if self._clint.timer_irq_pending() else 0
        # Defensive mask ensures direct test mutations to `mip_sw_ext` expose only MSIP/MEIP.
        return (self.mip_sw_ext & int(IrqBit.MSIE | IrqBit.MEIE)) | mtip

    def set_mstatus_irq_bits(self, *, mie: bool, mpie: bool) -> None:
        """Set `self.mstatus` interrupt flags `mie` and `mpie` with MPP hardwired to Machine."""
        self.mstatus = (
            int(MstatusBit.MPP_M)
            | (int(MstatusBit.MIE) if mie else 0)
            | (int(MstatusBit.MPIE) if mpie else 0)
        )

    def pending_interrupt(self) -> TrapCause | None:
        """Return highest-priority pending enabled IRQ (`MEIP > MSIP > MTIP`), or None."""
        # Global interrupt enable (MstatusBit.MIE) gates all maskable interrupts atomically.
        if not (self.mstatus & MstatusBit.MIE):
            return None
        pending = self.live_mip() & self.mie
        for bit, cause in (
            (IrqBit.MEIE, TrapCause.INT_M_EXT),
            (IrqBit.MSIE, TrapCause.INT_M_SW),
            (IrqBit.MTIE, TrapCause.INT_M_TIMER),
        ):
            if pending & bit:
                return cause
        return None

    def take_trap(self, pc: int, cause: int, tval: int, *, is_interrupt: bool) -> int:
        """Execute atomic trap entry: save context, disable IRQs, and return `mtvec` target."""
        # 1. 4-byte instruction alignment forces mepc[1:0] = 0; mtval keeps exact faulting value.
        self.mepc = pc & WORD_ALIGN_MASK
        self.mcause = u32(cause)
        self.mtval = u32(tval)

        # 2. Push current MIE -> MPIE and mask MIE = 0 atomically.
        self.set_mstatus_irq_bits(mie=False, mpie=bool(self.mstatus & MstatusBit.MIE))

        # 3. Dispatch to Direct base or Vectored (base + 4 * cause_code) handler address.
        base = self.mtvec & WORD_ALIGN_MASK
        mode = self.mtvec & MTVEC_MODE_MASK
        if is_interrupt and mode == MtvecMode.VECTORED:
            return u32(base + INSN_SIZE_BYTES * TrapCause(cause).code)
        return base

    def mret(self) -> int:
        """Execute `mret`: restore `MIE <- MPIE`, set `MPIE <- 1`, and return aligned `mepc`."""
        mpie = bool(self.mstatus & MstatusBit.MPIE)
        self.set_mstatus_irq_bits(mie=mpie, mpie=True)
        return self.mepc & WORD_ALIGN_MASK

    def exec_zicsr(
        self, funct3: int, csr_addr: int, rs1: int, rs1_u: int
    ) -> CsrAccessResult | None:
        """Execute one Zicsr op (`csrrw`/`csrrs`/`csrrc` + `*i`), or return None if illegal."""
        op_spec = _ZICSR_OPS.get(funct3)
        csr_spec = _CSR_SPECS.get(csr_addr)
        if op_spec is None or csr_spec is None:
            return None

        old_val = csr_spec.read(self)
        # Immediate variants use the 5-bit `rs1` field directly as zero-extended `uimm`.
        src_val = rs1 if op_spec.is_imm else rs1_u
        if op_spec.mode == CsrWriteMode.RW:
            new_val, do_write = src_val, True
        elif op_spec.mode == CsrWriteMode.RS:
            new_val, do_write = old_val | src_val, (rs1 != 0)
        else:
            # Explicit MASK32 XOR avoids negative Python bitwise inversions (~src_val).
            new_val, do_write = old_val & (MASK32 ^ src_val), (rs1 != 0)

        wrote_minstret = False
        if do_write:
            # Fail before writing rd so illegal writes to read-only CSRs leave rd untouched.
            if csr_spec.write is None:
                return None
            csr_spec.write(self, u32(new_val))
            wrote_minstret = csr_addr in (CsrAddr.MINSTRET, CsrAddr.MINSTRETH)

        return CsrAccessResult(rd_val=old_val, suppress_minstret=wrote_minstret)


# ---------------------------------------------------------------------------
# Declarative CSR Specification Table & WARL Write Handlers
# ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class _CsrSpec:
    """Read and optional WARL write behavior for one Machine-mode CSR."""

    read: Callable[[CsrBank], int]
    write: Callable[[CsrBank, int], None] | None = None


def _write_mstatus(bank: CsrBank, val: int) -> None:
    """Apply WARL `mstatus` masking: only MIE and MPIE are writable; MPP stays Machine."""
    bank.set_mstatus_irq_bits(mie=bool(val & MstatusBit.MIE), mpie=bool(val & MstatusBit.MPIE))


def _write_mie(bank: CsrBank, val: int) -> None:
    """Apply WARL `mie` masking: only MSIE, MTIE, and MEIE bits are writable."""
    bank.mie = val & int(IrqBit.MSIE | IrqBit.MTIE | IrqBit.MEIE)


def _write_mtvec(bank: CsrBank, val: int) -> None:
    """Apply WARL `mtvec` masking: 4-byte aligned base, reserved modes > 1 snap to Direct."""
    mode = val & MTVEC_MODE_MASK
    if mode > MtvecMode.VECTORED:
        mode = MtvecMode.DIRECT
    bank.mtvec = (val & WORD_ALIGN_MASK) | mode


def _write_mscratch(bank: CsrBank, val: int) -> None:
    """Write full 32-bit `mscratch` operating-system swap register."""
    bank.mscratch = val


def _write_mepc(bank: CsrBank, val: int) -> None:
    """Apply WARL `mepc` 4-byte alignment mask (`IALIGN=32`)."""
    bank.mepc = val & WORD_ALIGN_MASK


def _write_mcause(bank: CsrBank, val: int) -> None:
    """Write full 32-bit `mcause` trap cause register."""
    bank.mcause = val


def _write_mtval(bank: CsrBank, val: int) -> None:
    """Write full 32-bit `mtval` trap diagnostic register."""
    bank.mtval = val


def _write_mip(bank: CsrBank, val: int) -> None:
    """Write software-writable `mip` latches (`MSIP` and `MEIP`; `MTIP` is CLINT-driven)."""
    bank.mip_sw_ext = val & int(IrqBit.MSIE | IrqBit.MEIE)


_RO_ZERO_CSR = _CsrSpec(read=lambda _bank: 0)

_CSR_SPECS: dict[int, _CsrSpec] = {
    CsrAddr.MSTATUS: _CsrSpec(read=lambda b: b.mstatus, write=_write_mstatus),
    CsrAddr.MISA: _CsrSpec(read=lambda b: b.misa),
    CsrAddr.MIE: _CsrSpec(read=lambda b: b.mie, write=_write_mie),
    CsrAddr.MTVEC: _CsrSpec(read=lambda b: b.mtvec, write=_write_mtvec),
    CsrAddr.MSCRATCH: _CsrSpec(read=lambda b: b.mscratch, write=_write_mscratch),
    CsrAddr.MEPC: _CsrSpec(read=lambda b: b.mepc, write=_write_mepc),
    CsrAddr.MCAUSE: _CsrSpec(read=lambda b: b.mcause, write=_write_mcause),
    CsrAddr.MTVAL: _CsrSpec(read=lambda b: b.mtval, write=_write_mtval),
    CsrAddr.MIP: _CsrSpec(read=lambda b: b.live_mip(), write=_write_mip),
    CsrAddr.MCYCLE: _CsrSpec(
        read=lambda b: b.mcycle_counter.read_half(hi=False),
        write=lambda b, v: b.mcycle_counter.write_half(v, hi=False),
    ),
    CsrAddr.MCYCLEH: _CsrSpec(
        read=lambda b: b.mcycle_counter.read_half(hi=True),
        write=lambda b, v: b.mcycle_counter.write_half(v, hi=True),
    ),
    CsrAddr.MINSTRET: _CsrSpec(
        read=lambda b: b.minstret_counter.read_half(hi=False),
        write=lambda b, v: b.minstret_counter.write_half(v, hi=False),
    ),
    CsrAddr.MINSTRETH: _CsrSpec(
        read=lambda b: b.minstret_counter.read_half(hi=True),
        write=lambda b, v: b.minstret_counter.write_half(v, hi=True),
    ),
    CsrAddr.MVENDORID: _RO_ZERO_CSR,
    CsrAddr.MARCHID: _RO_ZERO_CSR,
    CsrAddr.MIMPID: _RO_ZERO_CSR,
    CsrAddr.MHARTID: _RO_ZERO_CSR,
}
