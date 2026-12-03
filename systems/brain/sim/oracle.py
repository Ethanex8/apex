"""Golden instruction-by-instruction RISC-V reference processor and System-on-Chip emulator.

Purpose:
  Serve as the unambiguous single source of truth for verifying every SystemVerilog CPU
  core (single-cycle and pipelined) and the scratch SysC (minimal C-subset) compiler.

Plain-English Glossary of Abbreviations Used Below:
  - RV32IM   : RISC-V 32-bit Base Integer instruction set (I) + integer multiply/divide (M).
  - ALU      : Arithmetic Logic Unit (combinational adder, bitwise logic, comparator, and shifter).
  - Zicsr    : RISC-V Control and Status Register Instructions extension for reading/updating CSRs.
  - IRQ      : Interrupt Request (asynchronous hardware signal pausing execution via trap entry).
  - Xapex MAC: Custom dual-16-bit saturating Multiply-Accumulate neural extension (`opcode = 0x0B`).
  - Memory   : Boot ROM, on-chip BRAM, QSPI flash XIP window, and external SDRAM.
  - MMIO     : Memory-Mapped Input/Output (`Clint` timer, `Uart0` console, reserved spine pages).

Usage:
  cpu = Oracle()
  cpu.load_words(BOOT_ROM_BASE, program_words)
  traces = cpu.run(max_steps=10_000)

Invariants:
  - Models architectural program counter (`pc`), `x0` through `x31` (`x0` hardwired to 0),
    32-bit saturating accumulator (`mac_acc`), 17 Machine-mode CSRs constrained via
    Write-Any/Read-Legal (WARL) bitmasks, CLINT/UART0 64 KB MMIO peripherals, and
    on-demand 4 KB chunked sparse memory.
  - Pre-fetch interrupt priority follows the RISC-V Privileged Spec: Machine External >
    Machine Software > Machine Timer (`MEIP > MSIP > MTIP`).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from bus import (
    BOOT_ROM_BASE,
    BOOT_ROM_SIZE,
    BRAM_BASE,
    BRAM_SIZE,
    CLINT_BASE,
    CLINT_SIZE,
    MMIO_STUB_BASE,
    MMIO_STUB_END,
    QSPI_BASE,
    QSPI_SIZE,
    SDRAM_BASE,
    SDRAM_SIZE,
    SYS_CLK_HZ,
    UART0_BASE,
    UART0_SIZE,
    UART_DEFAULT_BAUD,
    BusDevice,
    Clint,
    ClintReg,
    MemoryAccessFault,
    SparseMemory,
    SystemBus,
    Uart0,
    UartReg,
    UartStatus,
)
from csrs import CsrBank
from isa import (
    BITS_PER_BYTE,
    BYTE_MASK,
    FIELD_CSR,
    FIELD_FUNCT3,
    FIELD_FUNCT7,
    FIELD_OPCODE,
    FIELD_RD,
    FIELD_RS1,
    FIELD_RS2,
    IMM_B,
    IMM_I,
    IMM_J,
    IMM_S,
    IMM_U,
    INSN_EBREAK,
    INSN_ECALL,
    INSN_FENCE,
    INSN_FENCE_I,
    INSN_MRET,
    INSN_SIZE_BYTES,
    INSN_WFI,
    INT32_MAX,
    INT32_MIN,
    JALR_TARGET_MASK,
    MASK32,
    MASK64,
    MCAUSE_CODE_MASK,
    MISA_RV32IMX,
    MTVEC_MODE_MASK,
    SHAMT_MASK,
    UINT32_MAX,
    UINT64_MAX,
    UPPER20_MASK,
    WORD_ALIGN_LOW_BITS,
    WORD_ALIGN_MASK,
    WORD_BYTES,
    XLEN,
    AluFunct3,
    AluOp,
    BitField,
    BitSegment,
    BranchFunct3,
    Counter64,
    CsrAddr,
    DecodedInsn,
    Funct7,
    ImmFormat,
    IrqBit,
    JalrFunct3,
    LoadFunct3,
    MacFunct3,
    MiscMemFunct3,
    MstatusBit,
    MtvecMode,
    MulDivFunct3,
    Opcode,
    PrivFunct12,
    StoreFunct3,
    SystemFunct3,
    TrapCause,
    asm,
    decode_imm,
    enc_b,
    enc_i,
    enc_j,
    enc_mac,
    enc_r,
    enc_s,
    enc_u,
    pack_i16,
    s16,
    s32,
    sat32,
    sign_extend,
    trunc_div_s32,
    u32,
    unpack_i16_pair,
)

__all__ = [
    "BITS_PER_BYTE",
    "BOOT_ROM_BASE",
    "BOOT_ROM_SIZE",
    "BRAM_BASE",
    "BRAM_SIZE",
    "BYTE_MASK",
    "CLINT_BASE",
    "CLINT_SIZE",
    "FIELD_CSR",
    "FIELD_FUNCT3",
    "FIELD_FUNCT7",
    "FIELD_OPCODE",
    "FIELD_RD",
    "FIELD_RS1",
    "FIELD_RS2",
    "IMM_B",
    "IMM_I",
    "IMM_J",
    "IMM_S",
    "IMM_U",
    "INSN_EBREAK",
    "INSN_ECALL",
    "INSN_FENCE",
    "INSN_FENCE_I",
    "INSN_MRET",
    "INSN_SIZE_BYTES",
    "INSN_WFI",
    "INT32_MAX",
    "INT32_MIN",
    "JALR_TARGET_MASK",
    "MASK32",
    "MASK64",
    "MCAUSE_CODE_MASK",
    "MISA_RV32IMX",
    "MMIO_STUB_BASE",
    "MMIO_STUB_END",
    "MTVEC_MODE_MASK",
    "QSPI_BASE",
    "QSPI_SIZE",
    "SDRAM_BASE",
    "SDRAM_SIZE",
    "SHAMT_MASK",
    "SYS_CLK_HZ",
    "UART0_BASE",
    "UART0_SIZE",
    "UART_DEFAULT_BAUD",
    "UINT32_MAX",
    "UINT64_MAX",
    "UPPER20_MASK",
    "WORD_ALIGN_LOW_BITS",
    "WORD_ALIGN_MASK",
    "WORD_BYTES",
    "XLEN",
    "AluFunct3",
    "AluOp",
    "BitField",
    "BitSegment",
    "BranchFunct3",
    "BusDevice",
    "Clint",
    "ClintReg",
    "Counter64",
    "CsrAddr",
    "CsrBank",
    "DecodedInsn",
    "ExecOutcome",
    "Funct7",
    "ImmFormat",
    "IrqBit",
    "JalrFunct3",
    "LoadFunct3",
    "LoadSpec",
    "MacFunct3",
    "MemoryAccessFault",
    "MiscMemFunct3",
    "MstatusBit",
    "MtvecMode",
    "MulDivFunct3",
    "Opcode",
    "Oracle",
    "PrivFunct12",
    "SparseMemory",
    "StepTrace",
    "StoreFunct3",
    "SystemBus",
    "SystemFunct3",
    "TrapCause",
    "Uart0",
    "UartReg",
    "UartStatus",
    "asm",
    "decode_imm",
    "enc_b",
    "enc_i",
    "enc_j",
    "enc_mac",
    "enc_r",
    "enc_s",
    "enc_u",
    "pack_i16",
    "s16",
    "s32",
    "sat32",
    "sign_extend",
    "trunc_div_s32",
    "u32",
    "unpack_i16_pair",
]


# ---------------------------------------------------------------------------
# Commit Trace & Pending Execution Outcome Types
# ---------------------------------------------------------------------------
@dataclass
class StepTrace:
    """Record of one step executed by `Oracle.step()`.

    All integer address, word, and register fields (`pc`, `insn`, `next_pc`, `rd_val`,
    `mem_addr`, `mem_val`, and `trap_cause`) hold unsigned 32-bit values in [0, 2^32 - 1]
    (sub-word stores mask `mem_val` to 8/16 bits; signed loads sign-extend `mem_val` via
    `u32`). `rd` lies in 0..31, `mem_write` is False on loads and True on stores, and
    `interrupt` is True if and only if `trap_cause` (`mcause` Bit 31 = 1) came from an
    asynchronous interrupt rather than a synchronous exception.
    """

    pc: int
    insn: int
    next_pc: int
    rd: int = 0
    rd_val: int = 0
    mem_addr: int | None = None
    mem_val: int | None = None
    mem_write: bool = False
    trap_cause: int | None = None
    interrupt: bool = False


@dataclass(frozen=True)
class ExecOutcome:
    """Pending register writeback, next PC, and StepTrace metadata from a non-trapping instruction.

    All fault/permission checks succeed before any bus write, CSR write, or `mac_acc` update
    occurs. `rd` lies in 0..31, `rd_val` is normalized via `u32()` inside `Oracle._set_reg()`
    at retirement, `next_pc` and `mem_addr` hold unsigned 32-bit addresses in [0, 2^32 - 1]
    (or `None`), and `mem_val` holds a masked 8/16/32-bit payload on stores or `u32`-wrapped
    value on loads (`None` on non-memory ops).
    """

    rd: int = 0
    rd_val: int = 0
    next_pc: int | None = None          # None advances sequentially to cur_pc + 4
    mem_addr: int | None = None
    mem_val: int | None = None
    mem_write: bool = False
    # True when a Zicsr write targets minstret/minstreth so step() does not overwrite it.
    suppress_minstret: bool = False


@dataclass(frozen=True, slots=True)
class LoadSpec:
    """Byte transfer width and signedness rule for one RISC-V load instruction."""

    width: int
    signed: bool


# ---------------------------------------------------------------------------
# Declarative Instruction Execution Tables
# ---------------------------------------------------------------------------
def _rem_s32(rs1_s: int, rs2_s: int) -> int:
    """Compute signed 32-bit remainder honoring RISC-V `INT32_MIN / -1 == 0` semantics."""
    if rs1_s == INT32_MIN and rs2_s == -1:
        return 0
    return rs1_s - trunc_div_s32(rs1_s, rs2_s) * rs2_s


_ALU_OPS: dict[AluOp, Callable[[int, int], int]] = {
    AluOp.ADD: lambda lhs_u, rhs_u: lhs_u + rhs_u,
    AluOp.SUB: lambda lhs_u, rhs_u: lhs_u - rhs_u,
    AluOp.SLL: lambda lhs_u, rhs_u: lhs_u << (rhs_u & SHAMT_MASK),
    AluOp.SLT: lambda lhs_u, rhs_u: 1 if s32(lhs_u) < s32(rhs_u) else 0,
    AluOp.SLTU: lambda lhs_u, rhs_u: 1 if lhs_u < rhs_u else 0,
    AluOp.XOR: lambda lhs_u, rhs_u: lhs_u ^ rhs_u,
    AluOp.SRL: lambda lhs_u, rhs_u: lhs_u >> (rhs_u & SHAMT_MASK),
    AluOp.SRA: lambda lhs_u, rhs_u: s32(lhs_u) >> (rhs_u & SHAMT_MASK),
    AluOp.OR: lambda lhs_u, rhs_u: lhs_u | rhs_u,
    AluOp.AND: lambda lhs_u, rhs_u: lhs_u & rhs_u,
}

_MULDIV_OPS: dict[int, Callable[[int, int, int, int], int]] = {
    MulDivFunct3.MUL: lambda _u1, _u2, s1, s2: s1 * s2,
    MulDivFunct3.MULH: lambda _u1, _u2, s1, s2: (s1 * s2) >> XLEN,
    MulDivFunct3.MULHSU: lambda _u1, u2, s1, _s2: (s1 * u2) >> XLEN,
    MulDivFunct3.MULHU: lambda u1, u2, _s1, _s2: (u1 * u2) >> XLEN,
    MulDivFunct3.DIV: lambda _u1, _u2, s1, s2: trunc_div_s32(s1, s2),
    # RISC-V does not trap on division by zero; unsigned divu returns UINT32_MAX (all 1s).
    MulDivFunct3.DIVU: lambda u1, u2, _s1, _s2: UINT32_MAX if u2 == 0 else (u1 // u2),
    MulDivFunct3.REM: lambda _u1, _u2, s1, s2: _rem_s32(s1, s2),
    # Remainder by zero returns the original unsigned dividend unchanged.
    MulDivFunct3.REMU: lambda u1, u2, _s1, _s2: u1 if u2 == 0 else (u1 % u2),
}

_BRANCH_PREDS: dict[int, Callable[[int, int], bool]] = {
    BranchFunct3.BEQ: lambda a, b: a == b,
    BranchFunct3.BNE: lambda a, b: a != b,
    BranchFunct3.BLT: lambda a, b: s32(a) < s32(b),
    BranchFunct3.BGE: lambda a, b: s32(a) >= s32(b),
    BranchFunct3.BLTU: lambda a, b: a < b,
    BranchFunct3.BGEU: lambda a, b: a >= b,
}

_LOAD_SPECS: dict[int, LoadSpec] = {
    LoadFunct3.LB: LoadSpec(width=1, signed=True),
    LoadFunct3.LH: LoadSpec(width=2, signed=True),
    LoadFunct3.LW: LoadSpec(width=4, signed=False),
    LoadFunct3.LBU: LoadSpec(width=1, signed=False),
    LoadFunct3.LHU: LoadSpec(width=2, signed=False),
}

_STORE_WIDTHS: dict[int, int] = {
    StoreFunct3.SB: 1,
    StoreFunct3.SH: 2,
    StoreFunct3.SW: 4,
}


# ---------------------------------------------------------------------------
# Golden RISC-V Reference CPU Core
# ---------------------------------------------------------------------------
class Oracle:
    """Instruction-accurate RISC-V RV32IM + Zicsr + Xapex MAC reference CPU and System-on-Chip.

    Composes three explicit hardware subsystems:
      - Core computation state: `pc`, 32 general-purpose registers `regs` (`x0`..`x31`), and
        the 32-bit signed saturating `mac_acc` accumulator.
      - Privileged control (`self.csrs: CsrBank`): 17 Machine-mode CSRs, WARL masks,
        interrupt priority arbitration, and atomic trap entry/`mret` choreography.
      - Address-decoded interconnect (`self.bus: SystemBus`): Boot ROM, BRAM, QSPI XIP flash,
        SDRAM, CLINT 64-bit timer, UART0 serial console, and reserved MMIO stub pages.

    Primary entry points are `load_words()` / `load_bytes()`, `step()`, and `run()`.
    """

    def __init__(
        self,
        reset_pc: int = BOOT_ROM_BASE,
        uart_tx_callback: Callable[[int], None] | None = None,
    ) -> None:
        """Create an oracle booted to `reset_pc` with optional `uart_tx_callback`."""
        self.reset_pc = u32(reset_pc)
        self.bus = SystemBus(uart_tx_callback=uart_tx_callback)
        self.csrs = CsrBank(self.bus.clint)

        self.rom = self.bus.rom
        self.bram = self.bus.bram
        self.qspi = self.bus.qspi
        self.sdram = self.bus.sdram
        self.clint = self.bus.clint
        self.uart0 = self.bus.uart0
        self.mmio_stub = self.bus.mmio_stub

        self.reset()

    @property
    def mtime(self) -> int:
        """Return the current 64-bit CLINT `mtime` tick counter."""
        return self.bus.clint.mtime

    @mtime.setter
    def mtime(self, val: int) -> None:
        """Set the 64-bit CLINT `mtime` tick counter."""
        self.bus.clint.mtime = val

    @property
    def mtimecmp(self) -> int:
        """Return the current 64-bit CLINT `mtimecmp` alarm threshold."""
        return self.bus.clint.mtimecmp

    @mtimecmp.setter
    def mtimecmp(self, val: int) -> None:
        """Set the 64-bit CLINT `mtimecmp` alarm threshold."""
        self.bus.clint.mtimecmp = val

    @property
    def mstatus(self) -> int:
        """Return Machine Status CSR (`mstatus`)."""
        return self.csrs.mstatus

    @mstatus.setter
    def mstatus(self, val: int) -> None:
        """Set Machine Status CSR (`mstatus`)."""
        self.csrs.mstatus = val

    @property
    def misa(self) -> int:
        """Return read-only ISA capability CSR (`misa`)."""
        return self.csrs.misa

    @property
    def mie(self) -> int:
        """Return Machine Interrupt-Enable CSR (`mie`)."""
        return self.csrs.mie

    @mie.setter
    def mie(self, val: int) -> None:
        """Set Machine Interrupt-Enable CSR (`mie`)."""
        self.csrs.mie = val

    @property
    def mtvec(self) -> int:
        """Return Machine Trap-Vector Base-Address CSR (`mtvec`)."""
        return self.csrs.mtvec

    @mtvec.setter
    def mtvec(self, val: int) -> None:
        """Set Machine Trap-Vector Base-Address CSR (`mtvec`)."""
        self.csrs.mtvec = val

    @property
    def mscratch(self) -> int:
        """Return Machine Scratch CSR (`mscratch`)."""
        return self.csrs.mscratch

    @property
    def mepc(self) -> int:
        """Return Machine Exception Program Counter CSR (`mepc`)."""
        return self.csrs.mepc

    @mepc.setter
    def mepc(self, val: int) -> None:
        """Set Machine Exception Program Counter CSR (`mepc`)."""
        self.csrs.mepc = val

    @property
    def mcause(self) -> int:
        """Return Machine Trap Cause CSR (`mcause`)."""
        return self.csrs.mcause

    @property
    def mtval(self) -> int:
        """Return Machine Trap Value CSR (`mtval`)."""
        return self.csrs.mtval

    @property
    def mip_sw_ext(self) -> int:
        """Return latched software/external pending interrupt bits (`MSIP`/`MEIP`)."""
        return self.csrs.mip_sw_ext

    @mip_sw_ext.setter
    def mip_sw_ext(self, val: int) -> None:
        """Set latched software/external pending interrupt bits (`MSIP`/`MEIP`)."""
        self.csrs.mip_sw_ext = val

    @property
    def mcycle(self) -> int:
        """Return 64-bit hardware cycle counter (`mcycle`/`mcycleh`)."""
        return self.csrs.mcycle

    @mcycle.setter
    def mcycle(self, val: int) -> None:
        """Set 64-bit hardware cycle counter (`mcycle`/`mcycleh`)."""
        self.csrs.mcycle = val

    @property
    def minstret(self) -> int:
        """Return 64-bit retired-instruction counter (`minstret`/`minstreth`)."""
        return self.csrs.minstret

    @minstret.setter
    def minstret(self, val: int) -> None:
        """Set 64-bit retired-instruction counter (`minstret`/`minstreth`)."""
        self.csrs.minstret = val

    def reset(self, reset_pc: int | None = None) -> None:
        """Reset all CPU registers, CSRs, timers, and UART FIFOs to power-on state."""
        # Sparse ROM/Flash/RAM backing stores persist across warm resets so firmware stays loaded.
        if reset_pc is not None:
            self.reset_pc = u32(reset_pc)
        self.pc: int = self.reset_pc
        self.regs: list[int] = [0] * 32          # `x0`..`x31` (`regs[0]` stays 0 via _set_reg)
        self.mac_acc: int = 0                    # 32-bit signed saturating Xapex accumulator
        self.csrs.reset()
        self.bus.reset_peripherals()
        self.halted: bool = False                # Set True on `ebreak`; cleared on `run()`

    # -----------------------------------------------------------------------
    # Loader & Bus Delegation Helpers
    # -----------------------------------------------------------------------
    def load_bytes(self, addr: int, data: bytes | bytearray) -> None:
        """Load raw bytes into any mapped memory region, bypassing read-only protection."""
        self.bus.load_bytes(addr, data)

    def load_words(self, addr: int, words: list[int] | tuple[int, ...]) -> None:
        """Load 32-bit little-endian instruction or data words into any mapped memory region."""
        self.bus.load_words(addr, words)

    def push_uart_rx(self, data: bytes | bytearray | str) -> None:
        """Append bytes or Latin-1 text into the simulated UART0 receive FIFO."""
        self.bus.uart0.push_rx(data)

    def read_uart_tx(self, clear: bool = False) -> bytes:
        """Return all bytes transmitted to UART0 so far, optionally clearing the buffer."""
        return self.bus.uart0.read_tx(clear=clear)

    def bus_read(self, addr: int, width: int) -> int:
        """Perform a CPU bus read of `width` bytes across memory regions and MMIO devices."""
        return self.bus.read(addr, width)

    def bus_write(self, addr: int, width: int, val: int) -> None:
        """Perform a CPU bus write of `width` bytes across memory regions and MMIO devices."""
        self.bus.write(addr, width, val)

    def read_u32(self, addr: int) -> int:
        """Convenience helper to read an aligned 32-bit word from the system bus."""
        return self.bus.read(addr, WORD_BYTES)

    def write_u32(self, addr: int, val: int) -> None:
        """Convenience helper to write an aligned 32-bit word to the system bus."""
        self.bus.write(addr, WORD_BYTES, val)

    # -----------------------------------------------------------------------
    # Trap Entry, Register Writeback & Fetch
    # -----------------------------------------------------------------------
    def _trap_trace(
        self, cur_pc: int, insn: int, cause: int, tval: int, is_interrupt: bool = False
    ) -> StepTrace:
        """Enter trap via `self.csrs.take_trap()`, update `self.pc`, and build `StepTrace`."""
        target = self.csrs.take_trap(cur_pc, cause, tval, is_interrupt=is_interrupt)
        self.pc = target
        return StepTrace(
            pc=cur_pc,
            insn=insn,
            next_pc=target,
            trap_cause=u32(cause),
            interrupt=is_interrupt,
        )

    def _illegal_insn(self, d: DecodedInsn) -> StepTrace:
        """Record an illegal-instruction trap for decoded instruction `d`."""
        return self._trap_trace(d.pc, d.insn, TrapCause.ILLEGAL_INSN, d.insn)

    def _set_reg(self, rd: int, val: int) -> int:
        """Write `u32(val)` to `rd` (`x0` stays hardwired to `0`) and return the committed word."""
        if rd == 0:
            return 0
        u_val = u32(val)
        self.regs[rd] = u_val
        return u_val

    def _check_pending_interrupt(self, cur_pc: int) -> StepTrace | None:
        """Return a trap `StepTrace` if an enabled IRQ is pending (`MEIP > MSIP > MTIP`)."""
        cause = self.csrs.pending_interrupt()
        if cause is None:
            return None
        # Asynchronous interrupts arrive before instruction fetch, so insn=0 and mtval=0.
        return self._trap_trace(cur_pc, 0, cause, 0, is_interrupt=True)

    def _fetch_instruction(self, cur_pc: int) -> int | StepTrace:
        """Fetch an aligned 32-bit word from executable memory, or return a trap `StepTrace`."""
        if (cur_pc & WORD_ALIGN_LOW_BITS) != 0:
            return self._trap_trace(cur_pc, 0, TrapCause.INSN_MISALIGNED, cur_pc)
        if (word := self.bus.fetch_word(cur_pc)) is None:
            return self._trap_trace(cur_pc, 0, TrapCause.INSN_ACCESS_FAULT, cur_pc)
        return word

    def _jump_to(
        self, d: DecodedInsn, target: int, *, link: bool = False
    ) -> ExecOutcome | StepTrace:
        """Validate 4-byte target alignment and return jump `ExecOutcome` or a trap."""
        if target & WORD_ALIGN_LOW_BITS:
            return self._trap_trace(d.pc, d.insn, TrapCause.INSN_MISALIGNED, target)
        if link:
            return ExecOutcome(rd=d.rd, rd_val=d.link_pc, next_pc=target)
        return ExecOutcome(next_pc=target)

    # -----------------------------------------------------------------------
    # Modular Instruction-Family Execution Handlers
    # -----------------------------------------------------------------------
    def _exec_lui(self, d: DecodedInsn) -> ExecOutcome:
        """Execute `lui` (`rd = imm_u`)."""
        return ExecOutcome(rd=d.rd, rd_val=d.imm)

    def _exec_auipc(self, d: DecodedInsn) -> ExecOutcome:
        """Execute `auipc` (`rd = pc + imm_u`)."""
        return ExecOutcome(rd=d.rd, rd_val=d.pc + d.imm)

    def _exec_jal(self, d: DecodedInsn) -> ExecOutcome | StepTrace:
        """Execute `jal`, returning `ExecOutcome` or a misaligned-target trap."""
        return self._jump_to(d, u32(d.pc + d.imm), link=True)

    def _exec_jalr(self, d: DecodedInsn) -> ExecOutcome | StepTrace:
        """Execute `jalr`, returning `ExecOutcome` or an illegal/misaligned trap."""
        if d.funct3 != JalrFunct3.JALR:
            return self._illegal_insn(d)
        # Clears Bit 0 of (rs1 + imm); traps if Bit 1 stays set (4-byte alignment / IALIGN=32).
        target = u32((d.rs1_u + d.imm) & JALR_TARGET_MASK)
        return self._jump_to(d, target, link=True)

    def _exec_branch(self, d: DecodedInsn) -> ExecOutcome | StepTrace:
        """Evaluate a B-type conditional branch and return `ExecOutcome` or a trap."""
        pred = _BRANCH_PREDS.get(d.funct3)
        if pred is None:
            return self._illegal_insn(d)
        # An untaken branch ignores target alignment and advances cleanly to d.link_pc (cur_pc + 4).
        if not pred(d.rs1_u, d.rs2_u):
            return ExecOutcome()
        return self._jump_to(d, u32(d.pc + d.imm))

    def _exec_load(self, d: DecodedInsn) -> ExecOutcome | StepTrace:
        """Execute `lb`/`lh`/`lw`/`lbu`/`lhu`, returning `ExecOutcome` or an alignment/bus trap."""
        spec = _LOAD_SPECS.get(d.funct3)
        if spec is None:
            return self._illegal_insn(d)
        addr = u32(d.rs1_u + d.imm)
        # Natural alignment (addr & (width - 1)) is checked before bus lookup per privilege priority.
        if (addr & (spec.width - 1)) != 0:
            return self._trap_trace(d.pc, d.insn, TrapCause.LOAD_MISALIGNED, addr)

        try:
            raw = self.bus.read(addr, spec.width)
        except MemoryAccessFault:
            return self._trap_trace(d.pc, d.insn, TrapCause.LOAD_ACCESS_FAULT, addr)

        u_val = u32(sign_extend(raw, BITS_PER_BYTE * spec.width) if spec.signed else raw)
        return ExecOutcome(rd=d.rd, rd_val=u_val, mem_addr=addr, mem_val=u_val)

    def _exec_store(self, d: DecodedInsn) -> ExecOutcome | StepTrace:
        """Execute `sb`/`sh`/`sw`, returning `ExecOutcome` or an alignment/bus trap."""
        width = _STORE_WIDTHS.get(d.funct3)
        if width is None:
            return self._illegal_insn(d)
        addr = u32(d.rs1_u + d.imm)
        if (addr & (width - 1)) != 0:
            return self._trap_trace(d.pc, d.insn, TrapCause.STORE_MISALIGNED, addr)

        # Truncate rs2 down to 8, 16, or 32 low bits before writing little-endian bytes to bus.
        store_val = d.rs2_u & ((1 << (BITS_PER_BYTE * width)) - 1)
        try:
            self.bus.write(addr, width, store_val)
        except MemoryAccessFault:
            return self._trap_trace(d.pc, d.insn, TrapCause.STORE_ACCESS_FAULT, addr)
        return ExecOutcome(mem_addr=addr, mem_val=store_val, mem_write=True)

    def _exec_op_imm(self, d: DecodedInsn) -> ExecOutcome | StepTrace:
        """Execute RV32I immediate ALU instructions (`Opcode.OP_IMM`), or return a trap."""
        if d.funct3 == AluFunct3.SLL and d.funct7 != Funct7.BASE:
            return self._illegal_insn(d)
        if d.funct3 == AluFunct3.SRL_SRA and d.funct7 not in (Funct7.BASE, Funct7.ALT):
            return self._illegal_insn(d)
        alt = d.funct3 == AluFunct3.SRL_SRA and d.funct7 == Funct7.ALT
        alu_op = AluOp.from_fields(d.funct3, alt=alt)
        return ExecOutcome(rd=d.rd, rd_val=_ALU_OPS[alu_op](d.rs1_u, u32(d.imm)))

    def _exec_muldiv(self, d: DecodedInsn) -> ExecOutcome:
        """Execute all 8 RV32M multiply/divide instructions with RISC-V overflow/zero semantics."""
        res = _MULDIV_OPS[d.funct3](d.rs1_u, d.rs2_u, d.rs1_s, d.rs2_s)
        return ExecOutcome(rd=d.rd, rd_val=res)

    def _exec_op_reg(self, d: DecodedInsn) -> ExecOutcome | StepTrace:
        """Execute RV32I + RV32M register ALU instructions (`Opcode.OP`), or return a trap."""
        if d.funct7 == Funct7.MULDIV:
            return self._exec_muldiv(d)
        if d.funct7 == Funct7.BASE:
            alu_op = AluOp.from_fields(d.funct3, alt=False)
            return ExecOutcome(rd=d.rd, rd_val=_ALU_OPS[alu_op](d.rs1_u, d.rs2_u))
        if d.funct7 == Funct7.ALT and d.funct3 in (AluFunct3.ADD_SUB, AluFunct3.SRL_SRA):
            alu_op = AluOp.from_fields(d.funct3, alt=True)
            return ExecOutcome(rd=d.rd, rd_val=_ALU_OPS[alu_op](d.rs1_u, d.rs2_u))
        return self._illegal_insn(d)

    def _exec_misc_mem(self, d: DecodedInsn) -> ExecOutcome | StepTrace:
        """Execute `fence` / `fence.i` barriers as sequential no-ops, trapping other encodings."""
        if d.funct3 in (MiscMemFunct3.FENCE, MiscMemFunct3.FENCE_I):
            return ExecOutcome()
        return self._illegal_insn(d)

    def _exec_system(self, d: DecodedInsn) -> ExecOutcome | StepTrace:
        """Execute `ecall`/`ebreak`/`mret`/`wfi` and delegate Zicsr register accesses."""
        if d.funct3 == SystemFunct3.PRIV:
            # Exact full-word matching enforces reserved rd=x0/rs1=x0 zeros per privileged spec.
            if d.insn == INSN_ECALL:
                return self._trap_trace(d.pc, d.insn, TrapCause.ECALL_M, 0)
            if d.insn == INSN_EBREAK:
                self.halted = True
                return self._trap_trace(d.pc, d.insn, TrapCause.BREAKPOINT, d.pc)
            if d.insn == INSN_MRET:
                return ExecOutcome(next_pc=self.csrs.mret())
            if d.insn == INSN_WFI:
                return ExecOutcome()
            return self._illegal_insn(d)

        res = self.csrs.exec_zicsr(d.funct3, d.csr_addr, d.rs1, d.rs1_u)
        if res is None:
            return self._illegal_insn(d)
        return ExecOutcome(rd=d.rd, rd_val=res.rd_val, suppress_minstret=res.suppress_minstret)

    def _exec_mac(self, d: DecodedInsn) -> ExecOutcome | StepTrace:
        """Execute Xapex custom-0 dual-int16 saturating MAC instructions, or return a trap."""
        if d.funct7 != Funct7.BASE or d.funct3 not in (
            MacFunct3.ACC,
            MacFunct3.CLR,
            MacFunct3.SET,
            MacFunct3.GET,
        ):
            return self._illegal_insn(d)
        if d.funct3 in (MacFunct3.ACC, MacFunct3.CLR):
            a0, a1 = unpack_i16_pair(d.rs1_u)
            b0, b1 = unpack_i16_pair(d.rs2_u)
            base_acc = 0 if d.funct3 == MacFunct3.CLR else self.mac_acc
            self.mac_acc = sat32(base_acc + a0 * b0 + a1 * b1)
        elif d.funct3 == MacFunct3.SET:
            self.mac_acc = d.rs1_s
        return ExecOutcome(rd=d.rd, rd_val=self.mac_acc)

    # -----------------------------------------------------------------------
    # Single-Instruction Execution & Run Loop
    # -----------------------------------------------------------------------
    def step(self) -> StepTrace:
        """Advance CPU and CLINT timers by one instruction/trap and return its `StepTrace`."""
        cur_pc = self.pc
        # 1. Advance free-running 64-bit clocks pre-fetch (wrapped to 64 bits) so alarms fire.
        self.csrs.mcycle_counter.tick()
        self.bus.clint.tick()
        if (irq_trace := self._check_pending_interrupt(cur_pc)) is not None:
            return irq_trace

        # 2. Fetch aligned 32-bit instruction word at cur_pc.
        fetched = self._fetch_instruction(cur_pc)
        if isinstance(fetched, StepTrace):
            return fetched
        insn = fetched

        # 3. Slice common RISC-V bitfields, decode immediate, and latch source operands.
        d = DecodedInsn.decode(cur_pc, insn, self.regs)

        # 4. Dispatch by 7-bit major opcode under uniform ExecOutcome | StepTrace contract.
        handler = _OPCODE_HANDLERS.get(d.opcode)
        result = self._illegal_insn(d) if handler is None else handler(self, d)
        if isinstance(result, StepTrace):
            return result

        # 5. Retire: enforce hardwired x0 via _set_reg(), commit next_pc, and tick minstret.
        wb_val = self._set_reg(result.rd, result.rd_val)
        next_pc = d.link_pc if result.next_pc is None else result.next_pc
        self.pc = next_pc
        if not result.suppress_minstret:
            self.csrs.minstret_counter.tick()

        return StepTrace(
            pc=cur_pc,
            insn=insn,
            next_pc=next_pc,
            rd=result.rd,
            rd_val=wb_val,
            mem_addr=result.mem_addr,
            mem_val=result.mem_val,
            mem_write=result.mem_write,
        )

    def run(
        self,
        max_steps: int = 10_000,
        stop_on_ebreak: bool = True,
        stop_on_pc: int | None = None,
    ) -> list[StepTrace]:
        """Run up to `max_steps` steps, halting on `stop_on_ebreak` (`ebreak`) or `stop_on_pc`."""
        traces: list[StepTrace] = []
        self.halted = False
        for _ in range(max_steps):
            if stop_on_pc is not None and self.pc == u32(stop_on_pc):
                break
            tr = self.step()
            traces.append(tr)
            if stop_on_ebreak and tr.trap_cause == TrapCause.BREAKPOINT:
                break
        return traces


_OPCODE_HANDLERS: dict[int, Callable[[Oracle, DecodedInsn], ExecOutcome | StepTrace]] = {
    Opcode.LUI: Oracle._exec_lui,
    Opcode.AUIPC: Oracle._exec_auipc,
    Opcode.JAL: Oracle._exec_jal,
    Opcode.JALR: Oracle._exec_jalr,
    Opcode.BRANCH: Oracle._exec_branch,
    Opcode.LOAD: Oracle._exec_load,
    Opcode.STORE: Oracle._exec_store,
    Opcode.OP_IMM: Oracle._exec_op_imm,
    Opcode.OP: Oracle._exec_op_reg,
    Opcode.MISC_MEM: Oracle._exec_misc_mem,
    Opcode.SYSTEM: Oracle._exec_system,
    Opcode.CUSTOM0: Oracle._exec_mac,
}
