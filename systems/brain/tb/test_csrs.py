"""Unit tests for M-mode CSRs, WARL masks, counters, and priority interrupts in `csrs.py`.

Purpose:
  Verify Zicsr register/immediate variants, WARL scrubbing (`mstatus`/`mie`/`mip`/`mtvec`),
  read-only and unimplemented CSR trap semantics, 64-bit `mcycle`/`minstret`/`mtime`
  carry and rollover, vectored `mtvec` dispatch, and `MEIP > MSIP > MTIP` interrupt priority.

Usage:
  uv run --with pytest pytest -v systems/brain/tb/test_csrs.py

Invariants:
  - Pre-fetch interrupt priority strictly enforces External > Software > Timer (`MEIP > MSIP > MTIP`).
  - Synchronous exceptions ignore `MtvecMode.VECTORED` and enter `mtvec` base directly.
"""

from __future__ import annotations

import pytest
from bus import BOOT_ROM_BASE, BRAM_BASE, CLINT_BASE, ClintReg
from isa import (
    INSN_EBREAK,
    INSN_ECALL,
    INSN_MRET,
    INSN_SIZE_BYTES,
    MASK64,
    MCAUSE_CODE_MASK,
    MISA_RV32IMX,
    MTVEC_MODE_MASK,
    UINT32_MAX,
    WORD_ALIGN_MASK,
    AluFunct3,
    BranchFunct3,
    CsrAddr,
    IrqBit,
    MstatusBit,
    MtvecMode,
    StoreFunct3,
    SystemFunct3,
    TrapCause,
    asm,
)
from oracle import Oracle
from oracle_helpers import assert_insn_trap

UNIMPLEMENTED_CSR = 0x999
RESERVED_MTVEC_MODE_2 = 2
RESERVED_MTVEC_MODE_3 = 3
MSTATUS_RESERVED_UIE_BIT = 1 << 0
HANDLER_DONE_SENTINEL = 0x123


def _clint_ecall_handler(
    r_done: int,
    r_timer_cause: int,
    r_clint: int,
    r_clint_max: int,
) -> list[int]:
    """Assemble shared M-mode trap handler incrementing `mscratch` on ecall and disarming CLINT."""
    r_cause, r_scratch = 25, 26
    # Timer branch skips 7 synchronous ecall instructions (8 * 4 = 32 bytes)
    return [
        asm.csr_reg(SystemFunct3.CSRRS, rd=r_cause, csr_addr=CsrAddr.MCAUSE, rs1=0),
        asm.branch(BranchFunct3.BEQ, rs1=r_cause, rs2=r_timer_cause, offset=8 * INSN_SIZE_BYTES),
        asm.csr_reg(SystemFunct3.CSRRS, rd=r_scratch, csr_addr=CsrAddr.MSCRATCH, rs1=0),
        asm.alu_i(AluFunct3.ADD_SUB, rd=r_scratch, rs1=r_scratch, imm=1),
        asm.csr_reg(SystemFunct3.CSRRW, rd=0, csr_addr=CsrAddr.MSCRATCH, rs1=r_scratch),
        asm.csr_reg(SystemFunct3.CSRRS, rd=r_scratch, csr_addr=CsrAddr.MEPC, rs1=0),
        asm.alu_i(AluFunct3.ADD_SUB, rd=r_scratch, rs1=r_scratch, imm=INSN_SIZE_BYTES),
        asm.csr_reg(SystemFunct3.CSRRW, rd=0, csr_addr=CsrAddr.MEPC, rs1=r_scratch),
        INSN_MRET,
        asm.store(StoreFunct3.SW, rs2=r_clint_max, rs1=r_clint, offset=ClintReg.MTIMECMP_LO),
        asm.store(StoreFunct3.SW, rs2=r_clint_max, rs1=r_clint, offset=ClintReg.MTIMECMP_HI),
        asm.alu_i(AluFunct3.ADD_SUB, rd=r_done, rs1=0, imm=HANDLER_DONE_SENTINEL),
        INSN_MRET,
    ]


def test_clint_timer_interrupt_and_ecall_handler() -> None:
    """Verify synchronous `ecall` and CLINT timer interrupt inside a shared M-mode handler."""
    cpu = Oracle()
    handler_addr = BRAM_BASE
    r_done, r_timer_cause, r_clint, r_clint_max = 20, 21, 22, 23
    cpu.regs[r_timer_cause] = TrapCause.INT_M_TIMER
    cpu.regs[r_clint] = CLINT_BASE
    cpu.regs[r_clint_max] = UINT32_MAX
    cpu.load_words(handler_addr, _clint_ecall_handler(r_done, r_timer_cause, r_clint, r_clint_max))

    r_mtvec, r_main_clint, r_alarm, r_mie, r_mstatus, r_target, r_spins = 1, 2, 3, 4, 5, 6, 7
    cpu.regs[r_mtvec] = handler_addr
    cpu.regs[r_main_clint] = CLINT_BASE
    cpu.regs[r_alarm] = 30
    cpu.regs[r_mie] = IrqBit.MTIE
    cpu.regs[r_mstatus] = MstatusBit.MIE
    cpu.regs[r_target] = HANDLER_DONE_SENTINEL

    cpu.load_words(
        BOOT_ROM_BASE,
        [
            asm.csr_reg(SystemFunct3.CSRRW, rd=0, csr_addr=CsrAddr.MTVEC, rs1=r_mtvec),
            asm.store(StoreFunct3.SW, rs2=0, rs1=r_main_clint, offset=ClintReg.MTIMECMP_HI),
            asm.store(StoreFunct3.SW, rs2=r_alarm, rs1=r_main_clint, offset=ClintReg.MTIMECMP_LO),
            asm.csr_reg(SystemFunct3.CSRRW, rd=0, csr_addr=CsrAddr.MIE, rs1=r_mie),
            asm.csr_reg(SystemFunct3.CSRRW, rd=0, csr_addr=CsrAddr.MSTATUS, rs1=r_mstatus),
            INSN_ECALL,
            asm.alu_i(AluFunct3.ADD_SUB, rd=r_spins, rs1=r_spins, imm=1),
            asm.branch(BranchFunct3.BNE, rs1=r_done, rs2=r_target, offset=-INSN_SIZE_BYTES),
            INSN_EBREAK,
        ],
    )
    traces = cpu.run(max_steps=200)

    assert cpu.halted
    assert cpu.mscratch == 1
    assert cpu.regs[r_spins] == 8
    assert cpu.regs[r_done] == HANDLER_DONE_SENTINEL
    assert any(t.trap_cause == TrapCause.ECALL_M for t in traces)
    assert any(t.interrupt and t.trap_cause == TrapCause.INT_M_TIMER for t in traces)
    assert cpu.mcycle > cpu.minstret


@pytest.mark.parametrize(
    ("irq_bit", "cause"),
    [
        (IrqBit.MTIE, TrapCause.INT_M_TIMER),
        (IrqBit.MSIE, TrapCause.INT_M_SW),
        (IrqBit.MEIE, TrapCause.INT_M_EXT),
    ],
)
def test_vectored_mtvec_dispatch(irq_bit: int, cause: int) -> None:
    """Verify vectored `mtvec` interrupt slot jump addresses and saved trap CSRs."""
    cpu = Oracle()
    cpu.mtvec = BRAM_BASE | MtvecMode.VECTORED
    cpu.mie = irq_bit
    cpu.mstatus = MstatusBit.MIE
    if irq_bit == IrqBit.MTIE:
        cpu.mtimecmp = 0
    else:
        cpu.mip_sw_ext = irq_bit
        assert cpu.mip_sw_ext == irq_bit
    tr_irq = cpu.step()
    assert tr_irq.interrupt
    assert tr_irq.insn == 0
    assert tr_irq.next_pc == BRAM_BASE + INSN_SIZE_BYTES * (cause & MCAUSE_CODE_MASK)
    assert cpu.mcause == cause
    assert cpu.mepc == BOOT_ROM_BASE
    assert cpu.mtval == 0
    assert cpu.mstatus == (MstatusBit.MPIE | MstatusBit.MPP_M)


def test_vectored_mtvec_sync_ecall_fallback() -> None:
    """Verify synchronous `ecall` still jumps to `mtvec` base when vectored mode is enabled."""
    cpu = Oracle()
    cpu.mtvec = BRAM_BASE | MtvecMode.VECTORED
    cpu.load_words(BOOT_ROM_BASE, [INSN_ECALL])
    tr_ecall = cpu.step()
    assert not tr_ecall.interrupt
    assert tr_ecall.trap_cause == TrapCause.ECALL_M
    assert tr_ecall.next_pc == BRAM_BASE
    assert cpu.mcause == TrapCause.ECALL_M
    assert cpu.mepc == BOOT_ROM_BASE


def test_interrupt_masking_and_64bit_timer_threshold() -> None:
    """Verify `MstatusBit.MIE`/`mie` masking, 64-bit threshold, and `ebreak` + `mret`."""
    cpu = Oracle()
    r_out, r_ok = 10, 1
    for mstatus_val, mie_val in [(0, IrqBit.MTIE), (MstatusBit.MIE, 0)]:
        cpu.reset(reset_pc=BOOT_ROM_BASE)
        cpu.mstatus = mstatus_val
        cpu.mie = mie_val
        cpu.mtimecmp = 0
        cpu.load_words(BOOT_ROM_BASE, [asm.alu_i(AluFunct3.ADD_SUB, rd=r_out, rs1=0, imm=42)])
        tr_suppressed = cpu.step()
        assert tr_suppressed.trap_cause is None
        assert cpu.regs[r_out] == 42

    # Exact 64-bit Bit-63 threshold: timer preempts `ebreak` pre-fetch, handler runs `mret` back
    cpu.reset(reset_pc=BOOT_ROM_BASE)
    cpu.mtvec = BRAM_BASE
    cpu.mstatus = MstatusBit.MIE
    cpu.mie = IrqBit.MTIE
    cpu.mtimecmp = 0x8000_0000_0000_0005
    cpu.mtime = cpu.mtimecmp - 2
    r_clint, r_max = 2, 3
    cpu.regs[r_clint] = CLINT_BASE
    cpu.regs[r_max] = UINT32_MAX
    cpu.load_words(BOOT_ROM_BASE, [asm.alu_i(AluFunct3.ADD_SUB, rd=r_ok, rs1=0, imm=7), INSN_EBREAK])
    cpu.load_words(
        BRAM_BASE,
        [asm.store(StoreFunct3.SW, rs2=r_max, rs1=r_clint, offset=ClintReg.MTIMECMP_HI), INSN_MRET],
    )
    assert cpu.step().trap_cause is None
    assert cpu.regs[r_ok] == 7
    tr_irq = cpu.step()
    assert tr_irq.trap_cause == TrapCause.INT_M_TIMER
    assert not cpu.halted
    assert cpu.mepc == BOOT_ROM_BASE + INSN_SIZE_BYTES
    cpu.run(max_steps=5)
    assert cpu.halted
    assert cpu.mcause == TrapCause.BREAKPOINT


@pytest.mark.parametrize(
    ("mie_mask", "expected_cause"),
    [
        (IrqBit.MEIE | IrqBit.MSIE | IrqBit.MTIE, TrapCause.INT_M_EXT),
        (IrqBit.MSIE | IrqBit.MTIE, TrapCause.INT_M_SW),
    ],
)
def test_interrupt_priority_and_masked_fallthrough(mie_mask: int, expected_cause: int) -> None:
    """Verify External > Software > Timer priority and masked fallthrough via `CsrAddr.MIP`."""
    r_mip, r_mie, r_mstatus = 1, 2, 3
    cpu = Oracle()
    cpu.regs[r_mip] = IrqBit.MEIE | IrqBit.MSIE
    cpu.regs[r_mie] = mie_mask
    cpu.regs[r_mstatus] = MstatusBit.MIE
    cpu.mtimecmp = 0
    cpu.load_words(
        BOOT_ROM_BASE,
        [
            asm.csr_reg(SystemFunct3.CSRRW, rd=0, csr_addr=CsrAddr.MIP, rs1=r_mip),
            asm.csr_reg(SystemFunct3.CSRRW, rd=0, csr_addr=CsrAddr.MIE, rs1=r_mie),
            asm.csr_reg(SystemFunct3.CSRRW, rd=0, csr_addr=CsrAddr.MSTATUS, rs1=r_mstatus),
        ],
    )
    cpu.run(max_steps=3, stop_on_ebreak=False)
    tr = cpu.step()
    assert tr.interrupt
    assert tr.trap_cause == expected_cause
    assert cpu.mcause == expected_cause
    assert cpu.mtval == 0
    assert cpu.mepc == BOOT_ROM_BASE + 3 * INSN_SIZE_BYTES
    assert cpu.mstatus == (MstatusBit.MPIE | MstatusBit.MPP_M)


def test_zicsr_immediate_variants_and_rd_eq_rs1_swap() -> None:
    """Verify `csrrwi`/`csrrsi`/`csrrci`, `uimm=0` read-only queries, and `csrrw` `rd == rs1`."""
    cpu = Oracle()
    r_swap, r_pat, r_cwr, r_csi, r_cci, r_ro_i, r_ro_c, r_cause = 1, 2, 3, 4, 5, 6, 8, 7
    cpu.regs[r_swap] = 0xAA
    cpu.regs[r_pat] = 0x55
    prog = [
        asm.csr_reg(SystemFunct3.CSRRW, rd=0, csr_addr=CsrAddr.MCAUSE, rs1=r_pat),
        asm.csr_reg(SystemFunct3.CSRRS, rd=r_cause, csr_addr=CsrAddr.MCAUSE, rs1=0),
        asm.csr_reg(SystemFunct3.CSRRW, rd=r_swap, csr_addr=CsrAddr.MSCRATCH, rs1=r_swap),  # preserves pre-write x1
        asm.csr_imm(SystemFunct3.CSRRWI, rd=r_cwr, csr_addr=CsrAddr.MSCRATCH, uimm=0x0A),
        asm.csr_imm(SystemFunct3.CSRRSI, rd=r_csi, csr_addr=CsrAddr.MSCRATCH, uimm=0x05),
        asm.csr_imm(SystemFunct3.CSRRCI, rd=r_cci, csr_addr=CsrAddr.MSCRATCH, uimm=0x03),
        asm.csr_imm(SystemFunct3.CSRRSI, rd=r_ro_i, csr_addr=CsrAddr.MISA, uimm=0),         # uimm=0 reads `misa`
        asm.csr_imm(SystemFunct3.CSRRCI, rd=r_ro_c, csr_addr=CsrAddr.MISA, uimm=0),         # `csrrci` uimm=0 safe
        INSN_EBREAK,
    ]
    cpu.load_words(BOOT_ROM_BASE, prog)
    cpu.run()

    assert cpu.regs[r_cause] == 0x55
    assert cpu.regs[r_swap] == 0
    assert cpu.regs[r_cwr] == 0xAA
    assert cpu.regs[r_csi] == 0x0A
    assert cpu.regs[r_cci] == 0x0F
    assert cpu.mscratch == 0x0C
    assert cpu.regs[r_ro_i] == cpu.misa
    assert cpu.regs[r_ro_c] == cpu.misa


def test_zicsr_csrrc_mtval_mip_and_counters() -> None:
    """Verify `csrrc`, `mtval`/`mip` access, exact `mcycle` cadence, and `minstret` suppression."""
    cpu = Oracle()
    r_0f, r_03, r_csrrc, r_mtval, r_mip, r_cyc_lo, r_cyc_hi, r_ret_lo, r_ret_hi, r_ret_wi = (
        1, 2, 10, 11, 12, 13, 14, 15, 16, 17
    )
    cpu.regs[r_0f] = 0x0F
    cpu.regs[r_03] = 0x03
    # Index 6 sets `mcycle=0x0F`; index 7 ticks to 0x10; index 8 reads pre-retire `mcycle` (0x11)
    prog = [
        asm.csr_reg(SystemFunct3.CSRRW, rd=0, csr_addr=CsrAddr.MSCRATCH, rs1=r_0f),
        asm.csr_reg(SystemFunct3.CSRRC, rd=r_csrrc, csr_addr=CsrAddr.MSCRATCH, rs1=r_03),
        asm.csr_reg(SystemFunct3.CSRRW, rd=0, csr_addr=CsrAddr.MTVAL, rs1=r_0f),
        asm.csr_reg(SystemFunct3.CSRRS, rd=r_mtval, csr_addr=CsrAddr.MTVAL, rs1=0),
        asm.csr_reg(SystemFunct3.CSRRW, rd=0, csr_addr=CsrAddr.MIP, rs1=0),
        asm.csr_reg(SystemFunct3.CSRRS, rd=r_mip, csr_addr=CsrAddr.MIP, rs1=0),
        asm.csr_reg(SystemFunct3.CSRRW, rd=0, csr_addr=CsrAddr.MCYCLE, rs1=r_0f),
        asm.csr_reg(SystemFunct3.CSRRW, rd=0, csr_addr=CsrAddr.MCYCLEH, rs1=r_03),
        asm.csr_reg(SystemFunct3.CSRRS, rd=r_cyc_lo, csr_addr=CsrAddr.MCYCLE, rs1=0),
        asm.csr_reg(SystemFunct3.CSRRS, rd=r_cyc_hi, csr_addr=CsrAddr.MCYCLEH, rs1=0),
        asm.csr_reg(SystemFunct3.CSRRW, rd=0, csr_addr=CsrAddr.MINSTRET, rs1=r_0f),        # suppresses +1 this step
        asm.csr_reg(SystemFunct3.CSRRW, rd=0, csr_addr=CsrAddr.MINSTRETH, rs1=r_03),       # suppresses +1 this step
        asm.csr_reg(SystemFunct3.CSRRS, rd=r_ret_lo, csr_addr=CsrAddr.MINSTRET, rs1=0),
        asm.csr_reg(SystemFunct3.CSRRS, rd=r_ret_hi, csr_addr=CsrAddr.MINSTRETH, rs1=0),
        asm.csr_imm(SystemFunct3.CSRRWI, rd=r_ret_wi, csr_addr=CsrAddr.MINSTRET, uimm=5),  # uimm write suppresses +1
        INSN_EBREAK,
    ]
    cpu.load_words(BOOT_ROM_BASE, prog)
    cpu.run()

    assert cpu.regs[r_csrrc] == 0x0F
    assert cpu.mscratch == 0x0C
    assert cpu.regs[r_mtval] == 0x0F
    assert cpu.regs[r_mip] == 0
    assert cpu.regs[r_cyc_lo] == 0x11
    assert cpu.regs[r_cyc_hi] == 0x03
    assert cpu.regs[r_ret_lo] == 0x0F
    assert cpu.regs[r_ret_hi] == 0x03
    assert cpu.regs[r_ret_wi] == 0x11
    assert cpu.minstret == (0x03 << 32) | 5


def test_counter_carry_and_64bit_rollover() -> None:
    """Verify 32-bit low-to-high carry on `mtime`/`mcycle`/`minstret` and `MASK64` rollover."""
    cpu = Oracle()
    r_tmp = 1
    cpu.mtime = UINT32_MAX
    cpu.mcycle = UINT32_MAX
    cpu.minstret = UINT32_MAX
    cpu.load_words(BOOT_ROM_BASE, [asm.alu_i(AluFunct3.ADD_SUB, rd=r_tmp, rs1=0, imm=1)])
    cpu.step()
    assert cpu.mtime == 0x1_0000_0000
    assert cpu.mcycle == 0x1_0000_0000
    assert cpu.minstret == 0x1_0000_0000
    assert cpu.read_u32(CLINT_BASE + ClintReg.MTIME_LO) == 0
    assert cpu.read_u32(CLINT_BASE + ClintReg.MTIME_HI) == 1

    cpu.reset(reset_pc=BOOT_ROM_BASE)
    cpu.mtime = MASK64
    cpu.mcycle = MASK64
    cpu.minstret = MASK64
    cpu.load_words(BOOT_ROM_BASE, [asm.alu_i(AluFunct3.ADD_SUB, rd=r_tmp, rs1=0, imm=1)])
    cpu.step()
    assert cpu.mtime == 0
    assert cpu.mcycle == 0
    assert cpu.minstret == 0


def test_csr_warl_masks_and_mret_stack() -> None:
    """Verify CSR WARL masking, `mtvec` mode snapping, `ebreak` push, and `mret` pop."""
    cpu = Oracle()
    r_all1, r_mode2, r_mode3, r_mip_rd = 1, 2, 3, 10
    cpu.regs[r_all1] = UINT32_MAX
    cpu.regs[r_mode2] = BRAM_BASE | RESERVED_MTVEC_MODE_2
    cpu.regs[r_mode3] = BRAM_BASE | RESERVED_MTVEC_MODE_3
    prog = [
        asm.csr_reg(SystemFunct3.CSRRW, rd=0, csr_addr=CsrAddr.MSTATUS, rs1=r_all1),
        asm.csr_reg(SystemFunct3.CSRRW, rd=0, csr_addr=CsrAddr.MIE, rs1=r_all1),
        asm.csr_reg(SystemFunct3.CSRRW, rd=0, csr_addr=CsrAddr.MEPC, rs1=r_all1),
        INSN_EBREAK,                                     # index 3: stops `run()`, pushes MIE->MPIE
        asm.csr_reg(SystemFunct3.CSRRW, rd=0, csr_addr=CsrAddr.MIP, rs1=r_all1),
        asm.csr_reg(SystemFunct3.CSRRS, rd=r_mip_rd, csr_addr=CsrAddr.MIP, rs1=0),
        asm.csr_reg(SystemFunct3.CSRRW, rd=0, csr_addr=CsrAddr.MTVEC, rs1=r_mode2),
        asm.csr_reg(SystemFunct3.CSRRW, rd=0, csr_addr=CsrAddr.MTVEC, rs1=r_mode3),
    ]
    cpu.load_words(BOOT_ROM_BASE, prog)
    ebreak_pc = BOOT_ROM_BASE + 3 * INSN_SIZE_BYTES
    post_ebreak_pc = ebreak_pc + INSN_SIZE_BYTES
    cpu.run(stop_on_pc=ebreak_pc)

    assert cpu.mstatus == (MstatusBit.MIE | MstatusBit.MPIE | MstatusBit.MPP_M)
    assert cpu.mie == (IrqBit.MSIE | IrqBit.MTIE | IrqBit.MEIE)
    assert cpu.mepc == WORD_ALIGN_MASK

    assert cpu.step().trap_cause == TrapCause.BREAKPOINT
    assert cpu.mstatus == (MstatusBit.MPIE | MstatusBit.MPP_M)
    cpu.pc = post_ebreak_pc
    cpu.run(max_steps=3, stop_on_ebreak=False)
    assert cpu.regs[r_mip_rd] == (IrqBit.MSIE | IrqBit.MEIE)
    assert (cpu.mtvec & MTVEC_MODE_MASK) == MtvecMode.DIRECT
    cpu.step()
    assert (cpu.mtvec & MTVEC_MODE_MASK) == MtvecMode.DIRECT

    cpu.reset(reset_pc=BOOT_ROM_BASE)
    # Set unimplemented Bit 0 (UIE) to confirm WARL scrubbing clears stray bits across `mret`
    cpu.mstatus = MstatusBit.MIE | MstatusBit.MPP_M | MSTATUS_RESERVED_UIE_BIT
    cpu.mepc = BRAM_BASE
    cpu.load_words(BOOT_ROM_BASE, [INSN_MRET])
    cpu.step()
    assert cpu.mstatus == (MstatusBit.MPIE | MstatusBit.MPP_M)
    assert cpu.pc == BRAM_BASE


def test_ro_and_unimplemented_csr_trap_rules() -> None:
    """Verify read-only CSRs allow `rs1=0` reads and trap on non-zero `rs1` writes."""
    cpu = Oracle()
    r_wr_src, r_zero_reg, r_ro_dst = 1, 2, 10
    for ro_csr in (CsrAddr.MISA, CsrAddr.MVENDORID, CsrAddr.MARCHID, CsrAddr.MIMPID, CsrAddr.MHARTID):
        cpu.reset(reset_pc=BOOT_ROM_BASE)
        cpu.load_words(
            BOOT_ROM_BASE,
            [
                asm.csr_reg(SystemFunct3.CSRRS, rd=r_ro_dst, csr_addr=ro_csr, rs1=0),
                asm.csr_reg(SystemFunct3.CSRRC, rd=r_ro_dst, csr_addr=ro_csr, rs1=0),
                asm.csr_reg(SystemFunct3.CSRRW, rd=0, csr_addr=ro_csr, rs1=r_wr_src),
            ],
        )
        assert cpu.step().trap_cause is None
        assert cpu.regs[r_ro_dst] == (MISA_RV32IMX if ro_csr == CsrAddr.MISA else 0)
        assert cpu.step().trap_cause is None
        assert cpu.step().trap_cause == TrapCause.ILLEGAL_INSN

    for trap_insn in [
        asm.csr_reg(SystemFunct3.CSRRS, rd=r_ro_dst, csr_addr=CsrAddr.MISA, rs1=r_zero_reg),
        asm.csr_reg(SystemFunct3.CSRRC, rd=r_ro_dst, csr_addr=CsrAddr.MISA, rs1=r_zero_reg),
        asm.csr_imm(SystemFunct3.CSRRWI, rd=r_ro_dst, csr_addr=CsrAddr.MISA, uimm=0),
        asm.csr_reg(SystemFunct3.CSRRS, rd=r_ro_dst, csr_addr=UNIMPLEMENTED_CSR, rs1=0),
    ]:
        assert_insn_trap(cpu, trap_insn, TrapCause.ILLEGAL_INSN, regs={r_ro_dst: 0xBEEF_1234})


def test_trap_priority_and_mpie_clearing() -> None:
    """Verify trap entry clears `MPIE` when `MIE=0` and pending IRQ preempts bad fetch PCs."""
    # 1. Synchronous trap entered while MIE=0, MPIE=1 must copy MIE->MPIE (clearing MPIE to 0).
    cpu = Oracle()
    cpu.mtvec = BRAM_BASE
    cpu.mstatus = MstatusBit.MPIE | MstatusBit.MPP_M
    cpu.load_words(BOOT_ROM_BASE, [INSN_ECALL])
    tr_sync = cpu.step()
    assert not tr_sync.interrupt
    assert tr_sync.trap_cause == TrapCause.ECALL_M
    assert cpu.mstatus == MstatusBit.MPP_M

    # 2. Enabled pending timer IRQ preempts both misaligned fetch PC and unmapped fetch PC.
    unmapped_fetch_pc = 0x7000_0000
    for bad_pc in (BOOT_ROM_BASE + 2, unmapped_fetch_pc):
        cpu.reset(reset_pc=bad_pc)
        cpu.mtvec = BRAM_BASE
        cpu.mie = IrqBit.MTIE
        cpu.mstatus = MstatusBit.MIE
        cpu.mtimecmp = 0
        tr_irq = cpu.step()
        assert tr_irq.interrupt
        assert tr_irq.trap_cause == TrapCause.INT_M_TIMER
        assert tr_irq.next_pc == BRAM_BASE
        assert cpu.mcause == TrapCause.INT_M_TIMER
        assert cpu.mtval == 0
        assert cpu.mepc == (bad_pc & WORD_ALIGN_MASK)
        assert cpu.mstatus == (MstatusBit.MPIE | MstatusBit.MPP_M)

