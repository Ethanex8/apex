"""Unit tests for the golden Reduced Instruction Set Computer, Fifth Generation (RISC-V) emulator.

Purpose:
  Verify every 32-bit Arithmetic Logic Unit (ALU) and multiply/divide instruction family (RV32IM),
  control-and-status register Write-Any/Read-Legal (WARL) bitmask,
  64-bit Core-Local Interruptor (CLINT) timer and priority interrupts,
  Universal Asynchronous Receiver-Transmitter (UART0) First-In/First-Out (FIFO) queues,
  on-chip Block RAM (BRAM), external Synchronous Dynamic RAM (SDRAM),
  Quad Serial Peripheral Interface (QSPI) Execute-in-Place (XIP) flash,
  Memory-Mapped Input/Output (MMIO) peripheral windows,
  dual-16-bit saturating Multiply-Accumulate (Xapex MAC) accumulator,
  declarative bitfield/immediate codecs (`BitField`, `ImmFormat`, `decode_imm`),
  and alignment or memory-access fault traps in `systems/brain/sim/`.

Usage:
  uv run --with pytest --with pytest-cov pytest -v \\
    --cov=systems/brain/sim --cov-fail-under=95 systems/brain/tb/test_oracle.py

Invariants:
  - Achieves >=95% line and branch coverage across `systems/brain/sim/`.
  - Validates exact RISC-V trap causes, priority ordering (Machine External >
    Machine Software > Machine Timer, or MEIP > MSIP > MTIP), and peripheral bounds.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

BRAIN_SIM_DIR = Path(__file__).resolve().parents[1] / "sim"
if str(BRAIN_SIM_DIR) not in sys.path:
    sys.path.insert(0, str(BRAIN_SIM_DIR))

from oracle import (  # noqa: E402 — sys.path adjusted for repo-local sim package
    BOOT_ROM_BASE,
    BOOT_ROM_SIZE,
    BRAM_BASE,
    BRAM_SIZE,
    CLINT_BASE,
    CLINT_SIZE,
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
    MASK64,
    MCAUSE_CODE_MASK,
    MISA_RV32IMX,
    MMIO_STUB_BASE,
    MMIO_STUB_END,
    MTVEC_MODE_MASK,
    QSPI_BASE,
    QSPI_SIZE,
    SDRAM_BASE,
    SDRAM_SIZE,
    SYS_CLK_HZ,
    UART0_BASE,
    UART0_SIZE,
    UART_DEFAULT_BAUD,
    UINT32_MAX,
    UINT64_MAX,
    WORD_ALIGN_MASK,
    AluFunct3,
    AluOp,
    BitField,
    BranchFunct3,
    ClintReg,
    Counter64,
    CsrAddr,
    Funct7,
    IrqBit,
    LoadFunct3,
    MacFunct3,
    MemoryAccessFault,
    MstatusBit,
    MtvecMode,
    MulDivFunct3,
    Opcode,
    Oracle,
    SparseMemory,
    StoreFunct3,
    SystemFunct3,
    TrapCause,
    UartReg,
    UartStatus,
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
    u32,
    unpack_i16_pair,
)

UNIMPLEMENTED_CSR = 0x999
UNMAPPED_BUS_ADDR = 0x7000_0000
UNMAPPED_MMIO_OFFSET = 0x20
INVALID_INSN_WORD = 0xFFFF_FFFF
INVALID_JALR_FUNCT3 = 1
INVALID_BRANCH_FUNCT3 = 2
INVALID_MISC_MEM_FUNCT3 = 2
INVALID_FUNCT3 = 3
INVALID_MAC_FUNCT3 = 7
RESERVED_ZICSR_FUNCT3 = 4
RESERVED_MTVEC_MODE_2 = 2
RESERVED_MTVEC_MODE_3 = 3
INVALID_FUNCT7 = 0x7F
MSTATUS_RESERVED_UIE_BIT = 1 << 0
SYSTEM_UNKNOWN_PRIV = enc_i(0x7FF, 0, SystemFunct3.PRIV, 0, Opcode.SYSTEM)


def _assert_insn_trap(
    cpu: Oracle,
    insn: int,
    expected_cause: int,
    *,
    regs: dict[int, int] | None = None,
    expected_mtval: int | None = None,
) -> None:
    """Reset `cpu` at `BOOT_ROM_BASE`, run `insn`, and verify trap CSRs and unchanged registers."""
    cpu.reset(reset_pc=BOOT_ROM_BASE)
    if regs:
        for idx, val in regs.items():
            cpu.regs[idx] = val
    cpu.load_words(BOOT_ROM_BASE, [insn])
    tr = cpu.step()
    assert tr.trap_cause == expected_cause
    assert cpu.mcause == expected_cause
    assert cpu.mepc == BOOT_ROM_BASE
    assert cpu.mtval == (insn if expected_mtval is None else expected_mtval)
    if regs:
        for idx, val in regs.items():
            assert cpu.regs[idx] == val
    assert cpu.minstret == 0


def test_rv32i_alu_and_x0() -> None:
    """Verify RV32I register/immediate arithmetic, comparisons, bitwise logic, and hardwired `x0`."""
    cpu = Oracle()
    r_neg5, r_three, r_mask = 1, 2, 3
    r_add, r_sub, r_slt, r_sltu = 4, 5, 6, 7
    r_slti, r_sltiu, r_xori, r_ori, r_andi = 11, 12, 13, 14, 15
    r_xor, r_or, r_and = 17, 19, 20
    cpu.regs[r_mask] = 0x0000_00FF

    prog = [
        asm.alu_i(AluFunct3.ADD_SUB, rd=0, rs1=0, imm=10),
        asm.alu_i(AluFunct3.ADD_SUB, rd=r_neg5, rs1=0, imm=-5),
        asm.alu_i(AluFunct3.ADD_SUB, rd=r_three, rs1=0, imm=3),
        asm.alu_r(AluFunct3.ADD_SUB, rd=r_add, rs1=r_neg5, rs2=r_three),
        asm.alu_r(AluFunct3.ADD_SUB, rd=r_sub, rs1=r_neg5, rs2=r_three, funct7=Funct7.ALT),
        asm.alu_r(AluFunct3.SLT, rd=r_slt, rs1=r_neg5, rs2=r_three),
        asm.alu_r(AluFunct3.SLTU, rd=r_sltu, rs1=r_neg5, rs2=r_three),
        asm.alu_i(AluFunct3.SLT, rd=r_slti, rs1=r_neg5, imm=-1),
        asm.alu_i(AluFunct3.SLTU, rd=r_sltiu, rs1=r_neg5, imm=1),
        asm.alu_i(AluFunct3.XOR, rd=r_xori, rs1=r_mask, imm=0x0F),
        asm.alu_i(AluFunct3.OR, rd=r_ori, rs1=r_mask, imm=0x100),
        asm.alu_i(AluFunct3.AND, rd=r_andi, rs1=r_mask, imm=0x0F),
        asm.alu_r(AluFunct3.XOR, rd=r_xor, rs1=r_mask, rs2=r_three),
        asm.alu_r(AluFunct3.OR, rd=r_or, rs1=r_mask, rs2=r_three),
        asm.alu_r(AluFunct3.AND, rd=r_and, rs1=r_mask, rs2=r_three),
        INSN_EBREAK,
    ]
    cpu.load_words(BOOT_ROM_BASE, prog)
    cpu.run()

    assert cpu.regs[0] == 0
    assert cpu.regs[r_add] == u32(-2)
    assert cpu.regs[r_sub] == u32(-8)
    assert cpu.regs[r_slt] == 1
    assert cpu.regs[r_sltu] == 0
    assert cpu.regs[r_slti] == 1
    assert cpu.regs[r_sltiu] == 0
    assert cpu.regs[r_xori] == 0xF0
    assert cpu.regs[r_ori] == 0x1FF
    assert cpu.regs[r_andi] == 0x0F
    assert cpu.regs[r_xor] == 0xFC
    assert cpu.regs[r_or] == 0xFF
    assert cpu.regs[r_and] == 0x03


def test_rv32i_shifts_and_upper_immediates() -> None:
    """Verify RV32I immediate/register shifts (`sll`/`srl`/`sra`) and `lui`/`auipc` encoding."""
    cpu = Oracle()
    r_neg5, r_three = 1, 2
    r_srai, r_srli, r_slli, r_sll, r_srl, r_sra, r_lui, r_auipc = 8, 9, 10, 16, 18, 21, 22, 23
    auipc_insn = asm.auipc(rd=r_auipc, upper_bits=0x0000_1000)
    prog = [
        asm.alu_i(AluFunct3.ADD_SUB, rd=r_neg5, rs1=0, imm=-5),
        asm.alu_i(AluFunct3.ADD_SUB, rd=r_three, rs1=0, imm=3),
        asm.shift_i(AluFunct3.SRL_SRA, rd=r_srai, rs1=r_neg5, shamt=1, funct7=Funct7.ALT),
        asm.shift_i(AluFunct3.SRL_SRA, rd=r_srli, rs1=r_neg5, shamt=1),
        asm.shift_i(AluFunct3.SLL, rd=r_slli, rs1=r_three, shamt=2),
        asm.alu_r(AluFunct3.SLL, rd=r_sll, rs1=r_slli, rs2=r_three),
        asm.alu_r(AluFunct3.SRL_SRA, rd=r_srl, rs1=r_slli, rs2=r_three),
        asm.alu_r(AluFunct3.SRL_SRA, rd=r_sra, rs1=r_neg5, rs2=r_three, funct7=Funct7.ALT),
        asm.lui(rd=r_lui, upper_bits=0x1234_5000),
        auipc_insn,
        INSN_EBREAK,
    ]
    cpu.load_words(BOOT_ROM_BASE, prog)
    cpu.run()

    assert cpu.regs[r_srai] == u32(-3)
    assert cpu.regs[r_srli] == 0x7FFF_FFFD
    assert cpu.regs[r_slli] == 12
    assert cpu.regs[r_sll] == 96
    assert cpu.regs[r_srl] == 1
    assert cpu.regs[r_sra] == u32(-1)
    assert cpu.regs[r_lui] == 0x1234_5000
    assert cpu.regs[r_auipc] == BOOT_ROM_BASE + prog.index(auipc_insn) * INSN_SIZE_BYTES + 0x1000


def test_alu_wraparound_large_shifts_and_sltiu_sign_extend() -> None:
    """Verify 32-bit modulo wrap, shift-amount masking for `rs2 >= 32`, and `sltiu` `-1`."""
    cpu = Oracle()
    r_max, r_seven, r_sh35, r_neg16, r_msb = 1, 2, 3, 4, 5
    r_addi_w, r_add_w, r_sub_w, r_sll, r_srl, r_sra, r_sltiu = 10, 11, 12, 13, 14, 15, 16
    r_auipc_wrap = 17
    cpu.regs[r_max] = UINT32_MAX
    cpu.regs[r_seven] = 7
    cpu.regs[r_sh35] = 35                                # low 5 bits = 35 & 31 = 3
    cpu.regs[r_neg16] = u32(-16)
    cpu.regs[r_msb] = 0x8000_0000
    cpu.load_words(
        BOOT_ROM_BASE,
        [
            asm.alu_i(AluFunct3.ADD_SUB, rd=r_addi_w, rs1=r_max, imm=1),
            asm.alu_r(AluFunct3.ADD_SUB, rd=r_add_w, rs1=r_max, rs2=r_seven),
            asm.alu_r(AluFunct3.ADD_SUB, rd=r_sub_w, rs1=0, rs2=r_seven, funct7=Funct7.ALT),
            asm.alu_r(AluFunct3.SLL, rd=r_sll, rs1=r_seven, rs2=r_sh35),
            asm.alu_r(AluFunct3.SRL_SRA, rd=r_srl, rs1=r_msb, rs2=r_sh35),
            asm.alu_r(AluFunct3.SRL_SRA, rd=r_sra, rs1=r_neg16, rs2=r_sh35, funct7=Funct7.ALT),
            asm.alu_i(AluFunct3.SLTU, rd=r_sltiu, rs1=r_seven, imm=-1),  # 7 < u32(-1) -> 1
            INSN_EBREAK,
        ],
    )
    cpu.run()

    assert cpu.regs[r_addi_w] == 0
    assert cpu.regs[r_add_w] == 6
    assert cpu.regs[r_sub_w] == u32(-7)
    assert cpu.regs[r_sll] == 56
    assert cpu.regs[r_srl] == 0x1000_0000
    assert cpu.regs[r_sra] == u32(-2)
    assert cpu.regs[r_sltiu] == 1

    # `auipc` wraps cleanly modulo 2^32 when upper_bits pushes past 0xFFFF_FFFF
    cpu.reset(reset_pc=BRAM_BASE)
    cpu.load_words(BRAM_BASE, [asm.auipc(rd=r_auipc_wrap, upper_bits=0xF000_1000)])
    cpu.step()
    assert cpu.regs[r_auipc_wrap] == 0x0000_1000


def test_barrier_and_wait_nops() -> None:
    """Verify `fence`, `fence.i`, and `wfi` retire cleanly as sequential no-ops (`pc + 4`)."""
    cpu = Oracle()
    cpu.load_words(BOOT_ROM_BASE, [INSN_FENCE, INSN_FENCE_I, INSN_WFI])
    for step_idx in range(3):
        tr = cpu.step()
        assert tr.trap_cause is None
        assert tr.pc == BOOT_ROM_BASE + step_idx * INSN_SIZE_BYTES
        assert tr.next_pc == BOOT_ROM_BASE + (step_idx + 1) * INSN_SIZE_BYTES
    assert cpu.minstret == 3


def test_rv32m_multiplication_variants_and_truncation() -> None:
    """Verify `mul` low-word truncation plus `mulh`/`mulhsu`/`mulhu` upper-word sign divergence."""
    cpu = Oracle()
    r_neg7, r_three, r_neg1, r_msb, r_pow16 = 1, 2, 3, 4, 5
    r_mul_lo, r_mul_wrap, r_mulhu_carry = 10, 11, 12
    r_mulh_7, r_mulhsu_7, r_mulhu_7 = 13, 14, 15
    r_mulh_edge, r_mulhsu_edge, r_mulhu_edge = 16, 17, 18
    cpu.regs[r_neg7] = u32(-7)
    cpu.regs[r_three] = 3
    cpu.regs[r_neg1] = u32(-1)
    cpu.regs[r_msb] = 0x8000_0000
    cpu.regs[r_pow16] = 0x1_0000

    cpu.load_words(
        BOOT_ROM_BASE,
        [
            asm.muldiv(MulDivFunct3.MUL, rd=r_mul_lo, rs1=r_neg7, rs2=r_three),          # -7 * 3 -> -21
            asm.muldiv(MulDivFunct3.MUL, rd=r_mul_wrap, rs1=r_pow16, rs2=r_pow16),       # 2^16 * 2^16 low = 0
            asm.muldiv(MulDivFunct3.MULHU, rd=r_mulhu_carry, rs1=r_pow16, rs2=r_pow16),  # 2^16 * 2^16 high = 1
            asm.muldiv(MulDivFunct3.MULH, rd=r_mulh_7, rs1=r_neg7, rs2=r_three),         # -1
            asm.muldiv(MulDivFunct3.MULHSU, rd=r_mulhsu_7, rs1=r_neg7, rs2=r_three),     # -1
            asm.muldiv(MulDivFunct3.MULHU, rd=r_mulhu_7, rs1=r_neg7, rs2=r_three),       # 2
            asm.muldiv(MulDivFunct3.MULH, rd=r_mulh_edge, rs1=r_neg1, rs2=r_msb),        # (-1)*(-2^31) -> hi 0
            asm.muldiv(MulDivFunct3.MULHSU, rd=r_mulhsu_edge, rs1=r_neg1, rs2=r_msb),    # (-1)*(+2^31) -> hi -1
            asm.muldiv(MulDivFunct3.MULHU, rd=r_mulhu_edge, rs1=r_neg1, rs2=r_msb),      # -> 0x7FFF_FFFF
            INSN_EBREAK,
        ],
    )
    cpu.run()

    assert cpu.regs[r_mul_lo] == u32(-21)
    assert cpu.regs[r_mul_wrap] == 0
    assert cpu.regs[r_mulhu_carry] == 1
    assert cpu.regs[r_mulh_7] == u32(-1)
    assert cpu.regs[r_mulhsu_7] == u32(-1)
    assert cpu.regs[r_mulhu_7] == 2
    assert cpu.regs[r_mulh_edge] == 0
    assert cpu.regs[r_mulhsu_edge] == UINT32_MAX
    assert cpu.regs[r_mulhu_edge] == 0x7FFF_FFFF


def test_rv32m_division_truncation_overflow_and_div_by_zero() -> None:
    """Verify truncating `div`/`rem`, unsigned `divu`/`remu`, divide-by-zero, and `INT32_MIN`."""
    cpu = Oracle()
    r_pos7, r_neg7, r_pos3, r_neg3 = 1, 2, 3, 4
    r_imin, r_neg1, r_zero, r_big_u = 5, 6, 7, 8
    r_div_np, r_rem_np, r_div_pn, r_rem_pn, r_div_nn, r_rem_nn = 10, 11, 12, 13, 14, 15
    r_div_ovf, r_rem_ovf, r_div0, r_divu0, r_rem0, r_remu0, r_divu_hi, r_remu_hi = (
        16, 17, 18, 19, 20, 21, 22, 23
    )
    cpu.regs[r_pos7] = 7
    cpu.regs[r_neg7] = u32(-7)
    cpu.regs[r_pos3] = 3
    cpu.regs[r_neg3] = u32(-3)
    cpu.regs[r_imin] = u32(INT32_MIN)
    cpu.regs[r_neg1] = u32(-1)
    cpu.regs[r_zero] = 0
    cpu.regs[r_big_u] = 0x8000_0005                       # Bit 31 set: tests unsigned `divu`/`remu`

    cpu.load_words(
        BOOT_ROM_BASE,
        [
            asm.muldiv(MulDivFunct3.DIV, rd=r_div_np, rs1=r_neg7, rs2=r_pos3),   # -7 / 3 -> -2
            asm.muldiv(MulDivFunct3.REM, rd=r_rem_np, rs1=r_neg7, rs2=r_pos3),   # -7 % 3 -> -1
            asm.muldiv(MulDivFunct3.DIV, rd=r_div_pn, rs1=r_pos7, rs2=r_neg3),   # +7 / -3 -> -2
            asm.muldiv(MulDivFunct3.REM, rd=r_rem_pn, rs1=r_pos7, rs2=r_neg3),   # +7 % -3 -> +1
            asm.muldiv(MulDivFunct3.DIV, rd=r_div_nn, rs1=r_neg7, rs2=r_neg3),   # -7 / -3 -> +2
            asm.muldiv(MulDivFunct3.REM, rd=r_rem_nn, rs1=r_neg7, rs2=r_neg3),   # -7 % -3 -> -1
            asm.muldiv(MulDivFunct3.DIV, rd=r_div_ovf, rs1=r_imin, rs2=r_neg1),  # INT32_MIN / -1 -> INT32_MIN
            asm.muldiv(MulDivFunct3.REM, rd=r_rem_ovf, rs1=r_imin, rs2=r_neg1),  # INT32_MIN % -1 -> 0
            asm.muldiv(MulDivFunct3.DIV, rd=r_div0, rs1=r_neg7, rs2=r_zero),     # -7 / 0 -> -1
            asm.muldiv(MulDivFunct3.DIVU, rd=r_divu0, rs1=r_neg7, rs2=r_zero),   # u32(-7) / 0 -> UINT32_MAX
            asm.muldiv(MulDivFunct3.REM, rd=r_rem0, rs1=r_neg7, rs2=r_zero),     # -7 % 0 -> -7
            asm.muldiv(MulDivFunct3.REMU, rd=r_remu0, rs1=r_neg7, rs2=r_zero),   # u32(-7) % 0 -> u32(-7)
            asm.muldiv(MulDivFunct3.DIVU, rd=r_divu_hi, rs1=r_big_u, rs2=r_pos3),
            asm.muldiv(MulDivFunct3.REMU, rd=r_remu_hi, rs1=r_big_u, rs2=r_pos3),
            INSN_EBREAK,
        ],
    )
    cpu.run()

    assert cpu.regs[r_div_np] == u32(-2)
    assert cpu.regs[r_rem_np] == u32(-1)
    assert cpu.regs[r_div_pn] == u32(-2)
    assert cpu.regs[r_rem_pn] == 1
    assert cpu.regs[r_div_nn] == 2
    assert cpu.regs[r_rem_nn] == u32(-1)
    assert cpu.regs[r_div_ovf] == u32(INT32_MIN)
    assert cpu.regs[r_rem_ovf] == 0
    assert cpu.regs[r_div0] == UINT32_MAX
    assert cpu.regs[r_divu0] == UINT32_MAX
    assert cpu.regs[r_rem0] == u32(-7)
    assert cpu.regs[r_remu0] == u32(-7)
    assert cpu.regs[r_divu_hi] == 0x8000_0005 // 3
    assert cpu.regs[r_remu_hi] == 0x8000_0005 % 3


def test_conditional_branches_and_subroutine_calls() -> None:
    """Verify all six branch conditions (taken and untaken) and `jal`/`jalr` subroutine linkage."""
    cpu = Oracle()
    r_sum, r_i, r_limit, r_link = 1, 2, 3, 5
    r_neg1, r_pos1 = 10, 11
    cpu.regs[r_neg1] = u32(-1)
    cpu.regs[r_pos1] = 1
    prog = [
        asm.alu_i(AluFunct3.ADD_SUB, rd=r_sum, rs1=0, imm=0),      # 0x00: sum = 0
        asm.alu_i(AluFunct3.ADD_SUB, rd=r_i, rs1=0, imm=1),        # 0x04: i = 1
        asm.alu_i(AluFunct3.ADD_SUB, rd=r_limit, rs1=0, imm=6),    # 0x08: limit = 6
        asm.alu_r(AluFunct3.ADD_SUB, rd=r_sum, rs1=r_sum, rs2=r_i),  # 0x0C: sum += i
        asm.alu_i(AluFunct3.ADD_SUB, rd=r_i, rs1=r_i, imm=1),      # 0x10: i += 1
        asm.branch(BranchFunct3.BLT, rs1=r_i, rs2=r_limit, offset=-8),  # 0x14: loop -> 0x0C while i < 6
        asm.branch(BranchFunct3.BEQ, rs1=r_i, rs2=r_limit, offset=8),   # 0x18: `beq` 6, 6 (taken -> 0x20)
        INSN_EBREAK,                                     # 0x1C: skipped
        asm.branch(BranchFunct3.BNE, rs1=r_i, rs2=r_limit, offset=8),   # 0x20: `bne` 6, 6 (untaken -> 0x24)
        asm.branch(BranchFunct3.BGE, rs1=r_neg1, rs2=r_pos1, offset=8),   # 0x24: untaken
        asm.branch(BranchFunct3.BLTU, rs1=r_neg1, rs2=r_pos1, offset=8),  # 0x28: untaken
        asm.branch(BranchFunct3.BGEU, rs1=r_pos1, rs2=r_neg1, offset=8),  # 0x2C: untaken
        asm.branch(BranchFunct3.BGE, rs1=r_pos1, rs2=r_neg1, offset=8),   # 0x30: taken -> 0x38
        INSN_EBREAK,                                     # 0x34: skipped
        asm.branch(BranchFunct3.BLTU, rs1=r_pos1, rs2=r_neg1, offset=8),  # 0x38: taken -> 0x40
        INSN_EBREAK,                                     # 0x3C: skipped
        asm.branch(BranchFunct3.BGEU, rs1=r_neg1, rs2=r_pos1, offset=8),  # 0x40: taken -> 0x48
        INSN_EBREAK,                                     # 0x44: skipped
        asm.jal(rd=r_link, offset=8),                       # 0x48: call 0x50 (r_link = 0x4C)
        INSN_EBREAK,                                     # 0x4C: halt after return
        asm.alu_i(AluFunct3.ADD_SUB, rd=r_sum, rs1=r_sum, imm=100),  # 0x50: sum += 100
        asm.jalr(rd=0, rs1=r_link, offset=0),               # 0x54: return -> 0x4C
    ]
    cpu.load_words(BOOT_ROM_BASE, prog)
    cpu.run()

    assert cpu.regs[r_sum] == 115
    assert cpu.regs[r_link] == BOOT_ROM_BASE + 0x4C


def test_large_branch_and_jal_immediate_encodings() -> None:
    """Exercise upper scrambled immediate bits (B-type Bits 12..11; J-type Bits 11 and 19..12)."""
    cpu = Oracle()
    r_link_fwd, r_link_back, r_ok = 1, 2, 3
    # 1. BRAM (64 KB): forward B-type +2052 exercises Bit 11; negative -2048 hits Bit 12
    branch_fwd_pc = BRAM_BASE
    branch_target_pc = branch_fwd_pc + 2052               # +0x804 -> Bit 11 = 1
    back_landing_pc = branch_target_pc - 2048             # BRAM+4 -> Bit 12 = 1 (-4096 + 2048)
    cpu.reset(reset_pc=branch_fwd_pc)
    cpu.load_words(branch_fwd_pc, [asm.branch(BranchFunct3.BEQ, rs1=0, rs2=0, offset=2052)])
    cpu.load_words(branch_target_pc, [asm.branch(BranchFunct3.BEQ, rs1=0, rs2=0, offset=-2048)])
    cpu.load_words(back_landing_pc, [INSN_EBREAK])
    cpu.run(max_steps=3)
    assert cpu.halted
    assert cpu.mepc == back_landing_pc

    # 2. SDRAM (32 MB): +0x2_2800 and -0x2_27FC exercise Bits 19..12, Bit 11, and Bit 20
    sdram_start = SDRAM_BASE + 0x0010_0000
    jal_target = sdram_start + 0x0002_2800
    cpu.reset(reset_pc=sdram_start)
    cpu.load_words(sdram_start, [asm.jal(rd=r_link_fwd, offset=0x0002_2800)])
    cpu.load_words(jal_target, [asm.jal(rd=r_link_back, offset=INSN_SIZE_BYTES - 0x0002_2800)])
    cpu.load_words(
        sdram_start + INSN_SIZE_BYTES,
        [asm.alu_i(AluFunct3.ADD_SUB, rd=r_ok, rs1=0, imm=99), INSN_EBREAK],
    )
    cpu.run(max_steps=4)
    assert cpu.halted
    assert cpu.mepc == sdram_start + 2 * INSN_SIZE_BYTES
    assert cpu.regs[r_link_fwd] == sdram_start + INSN_SIZE_BYTES
    assert cpu.regs[r_link_back] == jal_target + INSN_SIZE_BYTES
    assert cpu.regs[r_ok] == 99


def test_negative_jal_jalr_offsets() -> None:
    """Verify negative `jal` and `jalr` byte offsets preserve return addresses cleanly."""
    cpu = Oracle()
    r_fwd, r_back = 6, 7
    cpu.reset(reset_pc=BRAM_BASE)
    cpu.load_words(
        BRAM_BASE,
        [
            asm.jal(rd=r_fwd, offset=8),                    # step 1: 0x00 -> 0x08 (r_fwd = BRAM+4)
            asm.jalr(rd=r_back, rs1=r_fwd, offset=-4),      # step 3: 0x04 -> 0x00 (r_back = BRAM+8)
            asm.jal(rd=0, offset=-4),                       # step 2: 0x08 -> 0x04
        ],
    )
    cpu.run(max_steps=3, stop_on_ebreak=False)
    assert cpu.regs[r_fwd] == BRAM_BASE + 4
    assert cpu.regs[r_back] == BRAM_BASE + 8
    assert cpu.pc == BRAM_BASE


def test_load_bytes_and_stop_on_pc() -> None:
    """Verify host `load_bytes` image loading and exact `run(stop_on_pc=...)` termination."""
    cpu = Oracle()
    r_out = 10
    cpu.reset(reset_pc=BRAM_BASE)
    insn_bytes = asm.alu_i(AluFunct3.ADD_SUB, rd=r_out, rs1=0, imm=37).to_bytes(4, "little")
    cpu.load_bytes(BRAM_BASE, insn_bytes)
    cpu.run(stop_on_pc=BRAM_BASE + INSN_SIZE_BYTES)
    assert cpu.regs[r_out] == 37


def test_memory_loads_stores_and_mmio_stub() -> None:
    """Verify little-endian byte/half/word loads and stores plus all 5 reserved MMIO stub pages."""
    cpu = Oracle()
    r_bram, r_val, r_sdram, r_stub, r_stub_hi = 1, 2, 3, 10, 12
    r_lb, r_lbu, r_lh, r_lhu, r_sh_lhu, r_mixed_lw, r_stub_lw, r_stub_lb, r_stub_lh = (
        4, 5, 6, 7, 8, 9, 11, 13, 14
    )
    cpu.regs[r_bram] = BRAM_BASE + 8
    cpu.regs[r_val] = 0x1122_80FF
    cpu.regs[r_sdram] = SDRAM_BASE + 0x1000
    cpu.regs[r_stub] = MMIO_STUB_BASE
    cpu.regs[r_stub_hi] = MMIO_STUB_BASE + 0x4_0000     # 5th stub page (0x8006_0000)

    # Little-endian bytes at SDRAM+0x1000: `sw` 0 -> `sh` 0x80FF at +2 -> `sb` 0xFF at +1
    prog = [
        asm.store(StoreFunct3.SW, rs2=r_val, rs1=r_bram, offset=-8),
        asm.load(LoadFunct3.LB, rd=r_lb, rs1=r_bram, offset=-8),
        asm.load(LoadFunct3.LBU, rd=r_lbu, rs1=r_bram, offset=-8),
        asm.load(LoadFunct3.LH, rd=r_lh, rs1=r_bram, offset=-8),
        asm.load(LoadFunct3.LHU, rd=r_lhu, rs1=r_bram, offset=-8),
        asm.store(StoreFunct3.SW, rs2=0, rs1=r_sdram, offset=0),
        asm.store(StoreFunct3.SH, rs2=r_val, rs1=r_sdram, offset=2),
        asm.load(LoadFunct3.LHU, rd=r_sh_lhu, rs1=r_sdram, offset=2),
        asm.store(StoreFunct3.SB, rs2=r_val, rs1=r_sdram, offset=1),
        asm.load(LoadFunct3.LW, rd=r_mixed_lw, rs1=r_sdram, offset=0),
        asm.store(StoreFunct3.SW, rs2=r_val, rs1=r_stub, offset=0),
        asm.load(LoadFunct3.LW, rd=r_stub_lw, rs1=r_stub, offset=0),
        asm.store(StoreFunct3.SB, rs2=r_val, rs1=r_stub_hi, offset=0),
        asm.load(LoadFunct3.LB, rd=r_stub_lb, rs1=r_stub_hi, offset=0),
        asm.store(StoreFunct3.SH, rs2=r_val, rs1=r_stub_hi, offset=2),
        asm.load(LoadFunct3.LH, rd=r_stub_lh, rs1=r_stub_hi, offset=2),
        INSN_EBREAK,
    ]
    cpu.load_words(BOOT_ROM_BASE, prog)
    cpu.run()

    assert cpu.regs[r_lb] == UINT32_MAX
    assert cpu.regs[r_lbu] == 0x0000_00FF
    assert cpu.regs[r_lh] == 0xFFFF_80FF
    assert cpu.regs[r_lhu] == 0x0000_80FF
    assert cpu.regs[r_sh_lhu] == 0x0000_80FF
    assert cpu.regs[r_mixed_lw] == 0x80FF_FF00
    assert cpu.regs[r_stub_lw] == 0x1122_80FF
    assert cpu.regs[r_stub_lb] == UINT32_MAX
    assert cpu.regs[r_stub_lh] == 0xFFFF_80FF

    # Verify middle reserved peripheral stub pages retain 32-bit words independently
    for page_offset in (0x1_0000, 0x2_0000, 0x3_0000):
        cpu.write_u32(MMIO_STUB_BASE + page_offset, 0xA5A5_0000 | page_offset)
        assert cpu.read_u32(MMIO_STUB_BASE + page_offset) == (0xA5A5_0000 | page_offset)

    cpu.write_u32(BRAM_BASE + 0x20, 0xDEAD_BEEF)
    assert cpu.read_u32(BRAM_BASE + 0x20) == 0xDEAD_BEEF


def test_memory_region_bounds_and_qspi_xip_exec() -> None:
    """Verify region end words, unmapped boundary faults, QSPI XIP fetch, and loader bounds."""
    cpu = Oracle()
    r_qspi = 5
    for base, size in [
        (BOOT_ROM_BASE, BOOT_ROM_SIZE),
        (BRAM_BASE, BRAM_SIZE),
        (QSPI_BASE, QSPI_SIZE),
        (SDRAM_BASE, SDRAM_SIZE),
        (CLINT_BASE, CLINT_SIZE),
        (UART0_BASE, UART0_SIZE),
        (MMIO_STUB_BASE, MMIO_STUB_END - MMIO_STUB_BASE),
    ]:
        last_valid = base + size - INSN_SIZE_BYTES
        assert cpu.read_u32(last_valid) == 0

    # First byte past each disjoint block (CLINT -> UART0 -> MMIO_STUB are contiguous) faults
    for first_unmapped in [
        BOOT_ROM_BASE + BOOT_ROM_SIZE,
        BRAM_BASE + BRAM_SIZE,
        QSPI_BASE + QSPI_SIZE,
        SDRAM_BASE + SDRAM_SIZE,
        MMIO_STUB_END,
    ]:
        with pytest.raises(MemoryAccessFault):
            cpu.read_u32(first_unmapped)

    # Read and execute directly from the external QSPI XIP flash window at its last valid word
    qspi_last_word = QSPI_BASE + QSPI_SIZE - INSN_SIZE_BYTES
    cpu.reset(reset_pc=qspi_last_word)
    cpu.load_words(qspi_last_word, [asm.alu_i(AluFunct3.ADD_SUB, rd=r_qspi, rs1=0, imm=77)])
    assert cpu.step().trap_cause is None
    assert cpu.regs[r_qspi] == 77

    with pytest.raises(MemoryAccessFault):
        cpu.load_bytes(UNMAPPED_BUS_ADDR, b"\x00")
    with pytest.raises(MemoryAccessFault):
        cpu.load_words(UNMAPPED_BUS_ADDR, [0])


@pytest.mark.parametrize(
    ("insn", "base_addr", "expected_mtval", "expected_cause"),
    [
        pytest.param(asm.load(LoadFunct3.LW, rd=2, rs1=1, offset=0), BRAM_BASE + 1, BRAM_BASE + 1, TrapCause.LOAD_MISALIGNED, id="lw-misalign"),
        pytest.param(asm.load(LoadFunct3.LH, rd=2, rs1=1, offset=1), BRAM_BASE, BRAM_BASE + 1, TrapCause.LOAD_MISALIGNED, id="lh-offset1-misalign"),
        pytest.param(asm.store(StoreFunct3.SH, rs2=2, rs1=1, offset=1), BRAM_BASE, BRAM_BASE + 1, TrapCause.STORE_MISALIGNED, id="sh-offset1-misalign"),
        pytest.param(asm.store(StoreFunct3.SW, rs2=2, rs1=1, offset=0), BRAM_BASE + 2, BRAM_BASE + 2, TrapCause.STORE_MISALIGNED, id="sw-misalign"),
        pytest.param(asm.load(LoadFunct3.LW, rd=2, rs1=1, offset=0), UNMAPPED_BUS_ADDR, UNMAPPED_BUS_ADDR, TrapCause.LOAD_ACCESS_FAULT, id="lw-unmapped"),
        pytest.param(asm.store(StoreFunct3.SW, rs2=2, rs1=1, offset=0), BOOT_ROM_BASE, BOOT_ROM_BASE, TrapCause.STORE_ACCESS_FAULT, id="sw-rom-ro"),
        pytest.param(asm.store(StoreFunct3.SW, rs2=2, rs1=1, offset=0), QSPI_BASE, QSPI_BASE, TrapCause.STORE_ACCESS_FAULT, id="sw-qspi-ro"),
        pytest.param(asm.store(StoreFunct3.SW, rs2=2, rs1=1, offset=0), UNMAPPED_BUS_ADDR, UNMAPPED_BUS_ADDR, TrapCause.STORE_ACCESS_FAULT, id="sw-unmapped"),
    ],
)
def test_load_store_alignment_and_ro_traps(
    insn: int, base_addr: int, expected_mtval: int, expected_cause: int
) -> None:
    """Verify alignment, read-only, and unmapped traps keep `rd`/`minstret` and set `mtval`."""
    cpu = Oracle()
    r_base, r_val = 1, 2
    _assert_insn_trap(
        cpu,
        insn,
        expected_cause,
        regs={r_base: base_addr, r_val: 0xCAFE_BABE},
        expected_mtval=expected_mtval,
    )


def test_step_trace_store_load_and_misalign_payloads() -> None:
    """Verify `StepTrace` fields across byte store, sign-extended load, and misaligned trap."""
    cpu = Oracle()
    r_base, r_val, r_lb, r_lh = 1, 2, 3, 4
    cpu.regs[r_base] = BRAM_BASE
    cpu.regs[r_val] = 0x1234_80FF
    sb_insn = asm.store(StoreFunct3.SB, rs2=r_val, rs1=r_base, offset=0)
    lb_insn = asm.load(LoadFunct3.LB, rd=r_lb, rs1=r_base, offset=0)
    lh_insn = asm.load(LoadFunct3.LH, rd=r_lh, rs1=r_base, offset=1)
    cpu.load_words(BOOT_ROM_BASE, [sb_insn, lb_insn, lh_insn])

    t_sb, t_lb, t_lh = cpu.step(), cpu.step(), cpu.step()
    assert t_sb.pc == BOOT_ROM_BASE
    assert t_sb.insn == sb_insn
    assert t_sb.mem_addr == BRAM_BASE
    assert t_sb.mem_val == 0xFF
    assert t_sb.mem_write
    assert t_lb.rd == r_lb
    assert t_lb.rd_val == UINT32_MAX
    assert t_lb.mem_val == UINT32_MAX
    assert not t_lb.mem_write
    assert t_lh.trap_cause == TrapCause.LOAD_MISALIGNED
    assert cpu.mtval == BRAM_BASE + 1


def test_jalr_bit0_snap_and_untaken_misaligned_branch() -> None:
    """Verify `jalr` Bit-0 snap with `rd == rs1` and untaken misaligned branch skipping trap."""
    cpu = Oracle()
    r_link_ptr = 2
    cpu.regs[r_link_ptr] = BRAM_BASE
    cpu.load_words(BOOT_ROM_BASE, [asm.jalr(rd=r_link_ptr, rs1=r_link_ptr, offset=1)])
    # Untaken branch with misaligned offset=2 must not trap because alignment applies when taken
    cpu.load_words(BRAM_BASE, [asm.branch(BranchFunct3.BNE, rs1=0, rs2=0, offset=2), INSN_EBREAK])
    traces = cpu.run(max_steps=2, stop_on_ebreak=False)
    assert len(traces) == 2
    assert traces[1].trap_cause is None
    assert cpu.regs[r_link_ptr] == BOOT_ROM_BASE + INSN_SIZE_BYTES
    assert cpu.pc == BRAM_BASE + INSN_SIZE_BYTES


def test_sparse_memory_4kb_page_crossing() -> None:
    """Verify `SparseMemory` multi-byte reads across a 4 KB chunk boundary."""
    cpu = Oracle()
    r_ptr, r_lo, r_hi = 1, 5, 6
    cross_addr = BRAM_BASE + SparseMemory.PAGE_SIZE - 2
    cpu.load_bytes(cross_addr, b"\x11\x22\x33\x44")
    cpu.regs[r_ptr] = cross_addr
    cpu.load_words(
        BOOT_ROM_BASE,
        [
            asm.load(LoadFunct3.LHU, rd=r_lo, rs1=r_ptr, offset=0),
            asm.load(LoadFunct3.LHU, rd=r_hi, rs1=r_ptr, offset=2),
            INSN_EBREAK,
        ],
    )
    cpu.run()
    assert cpu.regs[r_lo] == 0x2211
    assert cpu.regs[r_hi] == 0x4433
    assert cpu.bus_read(cross_addr + 1, 2) == 0x3322


def _clint_ecall_handler() -> list[int]:
    """Assemble shared M-mode trap handler incrementing `mscratch` on ecall and disarming CLINT."""
    r_timer_cause, r_clint, r_clint_max, r_cause, r_scratch, r_done = 21, 22, 23, 25, 26, 20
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
        asm.alu_i(AluFunct3.ADD_SUB, rd=r_done, rs1=0, imm=0x123),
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
    cpu.load_words(handler_addr, _clint_ecall_handler())

    r_mtvec, r_main_clint, r_alarm, r_mie, r_mstatus, r_target, r_spins = 1, 2, 3, 4, 5, 6, 7
    cpu.regs[r_mtvec] = handler_addr
    cpu.regs[r_main_clint] = CLINT_BASE
    cpu.regs[r_alarm] = 30
    cpu.regs[r_mie] = IrqBit.MTIE
    cpu.regs[r_mstatus] = MstatusBit.MIE
    cpu.regs[r_target] = 0x123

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
    assert cpu.regs[r_done] == 0x123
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


def test_clint_lo_hi_register_reads_and_writes() -> None:
    """Verify 32-bit CLINT `mtime`/`mtimecmp` reads/writes, tick advance, and unused offsets."""
    cpu = Oracle()
    r_0f, r_03, r_clint, r_mt_lo, r_mt_hi, r_cmp_lo, r_cmp_hi = 1, 2, 3, 18, 19, 20, 21
    cpu.regs[r_0f] = 0x0F
    cpu.regs[r_03] = 0x03
    cpu.regs[r_clint] = CLINT_BASE
    cpu.mtimecmp = 0x1122_3344_5566_7788
    # Store `ClintReg.MTIME_LO=0x0F`, store `ClintReg.MTIME_HI` ticks to 0x10, load ticks to 0x11
    prog = [
        asm.store(StoreFunct3.SW, rs2=r_0f, rs1=r_clint, offset=ClintReg.MTIME_LO),
        asm.store(StoreFunct3.SW, rs2=r_03, rs1=r_clint, offset=ClintReg.MTIME_HI),
        asm.load(LoadFunct3.LW, rd=r_mt_lo, rs1=r_clint, offset=ClintReg.MTIME_LO),
        asm.load(LoadFunct3.LW, rd=r_mt_hi, rs1=r_clint, offset=ClintReg.MTIME_HI),
        asm.load(LoadFunct3.LW, rd=r_cmp_lo, rs1=r_clint, offset=ClintReg.MTIMECMP_LO),
        asm.load(LoadFunct3.LW, rd=r_cmp_hi, rs1=r_clint, offset=ClintReg.MTIMECMP_HI),
        INSN_EBREAK,
    ]
    cpu.load_words(BOOT_ROM_BASE, prog)
    cpu.run()

    assert cpu.regs[r_mt_lo] == 0x11
    assert cpu.regs[r_mt_hi] == 0x03
    assert cpu.regs[r_cmp_lo] == 0x5566_7788
    assert cpu.regs[r_cmp_hi] == 0x1122_3344

    # Unused CLINT offsets read 0 and silently ignore writes
    assert cpu.read_u32(CLINT_BASE + UNMAPPED_MMIO_OFFSET) == 0
    cpu.write_u32(CLINT_BASE + UNMAPPED_MMIO_OFFSET, 0x1234)
    assert cpu.read_u32(CLINT_BASE + UNMAPPED_MMIO_OFFSET) == 0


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
        _assert_insn_trap(cpu, trap_insn, TrapCause.ILLEGAL_INSN, regs={r_ro_dst: 0xBEEF_1234})


def test_uart0_console_tx_rx_queues_and_baud() -> None:
    """Verify UART0 TX/RX queues, `sw` mask, `lb` sign-extend, `lw` `x0` pop, status, and baud."""
    tx_seen: list[int] = []
    cpu = Oracle(uart_tx_callback=tx_seen.append)
    cpu.push_uart_rx(bytes([ord("O"), ord("K"), ord("Z"), 0x80, ord("Q")]))

    r_uart, r_h, r_i, r_sw_a, r_baud_set = 1, 2, 3, 4, 5
    r_baud_rd, r_stat_pre, r_rx1, r_rx2, r_rx3, r_rx_lb, r_tx_rd, r_stat_post = (
        8, 9, 10, 11, 12, 13, 14, 15
    )
    cpu.regs[r_uart] = UART0_BASE
    cpu.regs[r_h] = ord("H")
    cpu.regs[r_i] = ord("i")
    cpu.regs[r_sw_a] = 0xDEAD_0021
    cpu.regs[r_baud_set] = 25

    prog = [
        asm.store(StoreFunct3.SB, rs2=r_h, rs1=r_uart, offset=UartReg.TXDATA),
        asm.store(StoreFunct3.SB, rs2=r_i, rs1=r_uart, offset=UartReg.TXDATA),
        asm.store(StoreFunct3.SW, rs2=r_sw_a, rs1=r_uart, offset=UartReg.TXDATA),
        asm.store(StoreFunct3.SW, rs2=r_baud_set, rs1=r_uart, offset=UartReg.BAUDDIV),
        asm.load(LoadFunct3.LW, rd=r_baud_rd, rs1=r_uart, offset=UartReg.BAUDDIV),
        asm.store(StoreFunct3.SW, rs2=r_baud_set, rs1=r_uart, offset=UartReg.STATUS),
        asm.load(LoadFunct3.LW, rd=r_stat_pre, rs1=r_uart, offset=UartReg.STATUS),
        asm.load(LoadFunct3.LW, rd=r_rx1, rs1=r_uart, offset=UartReg.RXDATA),
        asm.load(LoadFunct3.LW, rd=r_rx2, rs1=r_uart, offset=UartReg.RXDATA),
        asm.load(LoadFunct3.LBU, rd=r_rx3, rs1=r_uart, offset=UartReg.RXDATA),
        asm.load(LoadFunct3.LB, rd=r_rx_lb, rs1=r_uart, offset=UartReg.RXDATA),
        asm.load(LoadFunct3.LW, rd=0, rs1=r_uart, offset=UartReg.RXDATA),
        asm.load(LoadFunct3.LW, rd=r_tx_rd, rs1=r_uart, offset=UartReg.TXDATA),
        asm.load(LoadFunct3.LW, rd=r_stat_post, rs1=r_uart, offset=UartReg.STATUS),
        INSN_EBREAK,
    ]
    cpu.load_words(BOOT_ROM_BASE, prog)
    cpu.run()

    assert cpu.read_uart_tx(clear=True) == b"Hi!"
    assert cpu.read_uart_tx() == b""
    assert bytes(tx_seen) == b"Hi!"
    assert cpu.regs[r_baud_rd] == 25
    assert (cpu.regs[r_stat_pre] & UartStatus.RX_VALID) == UartStatus.RX_VALID
    assert (cpu.regs[r_stat_pre] & UartStatus.TX_READY) == UartStatus.TX_READY
    assert (cpu.regs[r_stat_pre] & UartStatus.TX_EMPTY) == UartStatus.TX_EMPTY
    assert cpu.regs[r_rx1] == ord("O")
    assert cpu.regs[r_rx2] == ord("K")
    assert cpu.regs[r_rx3] == ord("Z")
    assert cpu.regs[r_rx_lb] == u32(-128)
    assert cpu.regs[0] == 0
    assert cpu.regs[r_tx_rd] == 0
    assert (cpu.regs[r_stat_post] & UartStatus.RX_VALID) == 0


def test_uart0_reset_unmapped_offsets_and_no_callback() -> None:
    """Verify UART0 baud clamping, unmapped register reads/writes, `reset()`, and no-callback mode."""
    cpu = Oracle()
    cpu.write_u32(UART0_BASE + UartReg.BAUDDIV, 0)
    assert cpu.read_u32(UART0_BASE + UartReg.BAUDDIV) == 1
    assert cpu.read_u32(UART0_BASE + UNMAPPED_MMIO_OFFSET) == 0
    cpu.write_u32(UART0_BASE + UNMAPPED_MMIO_OFFSET, 0x1234)
    assert cpu.read_u32(UART0_BASE + UNMAPPED_MMIO_OFFSET) == 0
    assert cpu.read_u32(UART0_BASE + UartReg.RXDATA) == 0

    cpu.write_u32(UART0_BASE + UartReg.TXDATA, ord("X"))
    cpu.push_uart_rx("Y")
    cpu.mtime = 50
    cpu.mtimecmp = 10
    assert cpu.clint.timer_irq_pending()
    cpu.reset()
    assert cpu.read_uart_tx() == b""
    assert (cpu.read_u32(UART0_BASE + UartReg.STATUS) & UartStatus.RX_VALID) == 0
    assert cpu.read_u32(UART0_BASE + UartReg.BAUDDIV) == SYS_CLK_HZ // UART_DEFAULT_BAUD
    assert cpu.mtime == 0
    assert cpu.mtimecmp == UINT64_MAX
    assert not cpu.clint.timer_irq_pending()

    no_cb_cpu = Oracle()
    no_cb_cpu.write_u32(UART0_BASE + UartReg.TXDATA, ord("!"))
    assert no_cb_cpu.read_uart_tx() == b"!"


def test_bus_invalid_widths_and_sparse_region_faults() -> None:
    """Verify host `bus_read`/`bus_write` and `SparseMemory` reject bad widths or addresses."""
    cpu = Oracle()
    for bad_addr, width in [
        (CLINT_BASE + 1, 4),
        (CLINT_BASE, 1),
        (UART0_BASE + 1, 1),
        (UART0_BASE, 2),
        (UART0_BASE + UartReg.STATUS, 1),
        (UART0_BASE + UartReg.BAUDDIV, 1),
        (BRAM_BASE, 3),
    ]:
        with pytest.raises(MemoryAccessFault):
            cpu.bus_read(bad_addr, width)
        with pytest.raises(MemoryAccessFault):
            cpu.bus_write(bad_addr, width, 0)

    with pytest.raises(MemoryAccessFault):
        cpu.bram.read_bytes(UNMAPPED_BUS_ADDR, 1)
    with pytest.raises(MemoryAccessFault):
        cpu.bram.write_bytes(UNMAPPED_BUS_ADDR, 1, 0)
    with pytest.raises(MemoryAccessFault):
        cpu.clint.read_bytes(UNMAPPED_BUS_ADDR, 4)
    with pytest.raises(MemoryAccessFault):
        cpu.clint.write_bytes(UNMAPPED_BUS_ADDR, 4, 0)
    with pytest.raises(MemoryAccessFault):
        cpu.uart0.read_bytes(UNMAPPED_BUS_ADDR, 1)
    with pytest.raises(MemoryAccessFault):
        cpu.uart0.write_bytes(UNMAPPED_BUS_ADDR, 1, 0)


def test_cpu_mmio_width_traps_and_non_executable_fetches() -> None:
    """Verify CPU traps on bad CLINT/UART0 widths and refuses non-executable instruction fetches."""
    cpu = Oracle()
    r_ptr, r_dst = 1, 2
    bad_mmio_cases = [
        (asm.load(LoadFunct3.LB, rd=r_dst, rs1=r_ptr, offset=0), CLINT_BASE, CLINT_BASE, TrapCause.LOAD_ACCESS_FAULT),
        (asm.load(LoadFunct3.LH, rd=r_dst, rs1=r_ptr, offset=0), UART0_BASE, UART0_BASE, TrapCause.LOAD_ACCESS_FAULT),
        (
            asm.store(StoreFunct3.SB, rs2=0, rs1=r_ptr, offset=UartReg.STATUS),
            UART0_BASE,
            UART0_BASE + UartReg.STATUS,
            TrapCause.STORE_ACCESS_FAULT,
        ),
        (
            asm.store(StoreFunct3.SB, rs2=0, rs1=r_ptr, offset=UartReg.BAUDDIV),
            UART0_BASE,
            UART0_BASE + UartReg.BAUDDIV,
            TrapCause.STORE_ACCESS_FAULT,
        ),
    ]
    for bad_insn, ptr, fault_addr, expected_cause in bad_mmio_cases:
        _assert_insn_trap(cpu, bad_insn, expected_cause, regs={r_ptr: ptr}, expected_mtval=fault_addr)

    # Fetching from `UartReg.RXDATA` must trap WITHOUT popping queued RX FIFO
    cpu.reset(reset_pc=UART0_BASE + UartReg.RXDATA)
    cpu.push_uart_rx("A")
    assert cpu.step().trap_cause == TrapCause.INSN_ACCESS_FAULT
    assert cpu.read_u32(UART0_BASE + UartReg.RXDATA) == ord("A")

    for non_exec_pc in (CLINT_BASE, MMIO_STUB_BASE, UNMAPPED_BUS_ADDR):
        cpu.reset(reset_pc=non_exec_pc)
        assert cpu.step().trap_cause == TrapCause.INSN_ACCESS_FAULT


def test_xapex_custom_mac_dot_product_and_saturation() -> None:
    """Verify Xapex `mac`, `mac.clr`, `mac.set`, `mac.get`, `x0` writeback, and +/- saturation."""
    cpu = Oracle()
    r_bias, r_p1_a, r_p1_b, r_p2_a, r_p2_b, r_max, r_min = 1, 2, 3, 4, 5, 6, 7
    r_set, r_acc1, r_acc2, r_get, r_hi, r_pos_sat, r_neg_sat, r_neg_stay = (
        10, 11, 12, 13, 14, 15, 16, 17
    )
    cpu.regs[r_bias] = 1000
    cpu.regs[r_p1_a] = pack_i16(10, -20)
    cpu.regs[r_p1_b] = pack_i16(5, 6)
    cpu.regs[r_p2_a] = pack_i16(30, -40)
    cpu.regs[r_p2_b] = pack_i16(-7, 8)
    cpu.regs[r_max] = pack_i16(32767, 32767)
    cpu.regs[r_min] = pack_i16(-32768, -32768)

    prog = [
        enc_mac(rd=r_set, rs1=r_bias, funct3=MacFunct3.SET),
        enc_mac(rd=r_acc1, rs1=r_p1_a, rs2=r_p1_b, funct3=MacFunct3.ACC),
        enc_mac(rd=r_acc2, rs1=r_p2_a, rs2=r_p2_b, funct3=MacFunct3.ACC),
        enc_mac(rd=r_get, funct3=MacFunct3.GET),
        enc_mac(rd=r_hi, rs1=r_max, rs2=r_max, funct3=MacFunct3.CLR),
        enc_mac(rd=r_pos_sat, rs1=r_max, rs2=r_max, funct3=MacFunct3.ACC),
        enc_mac(rd=0, rs1=r_min, rs2=r_min, funct3=MacFunct3.CLR),
        enc_mac(rd=r_neg_sat, rs1=r_max, rs2=r_min, funct3=MacFunct3.CLR),
        enc_mac(rd=r_neg_sat, rs1=r_max, rs2=r_min, funct3=MacFunct3.ACC),
        enc_mac(rd=r_neg_stay, rs1=r_max, rs2=r_min, funct3=MacFunct3.ACC),
        INSN_EBREAK,
    ]
    cpu.load_words(BOOT_ROM_BASE, prog)
    cpu.run()

    assert cpu.regs[r_set] == 1000
    assert cpu.regs[r_acc1] == 930
    assert cpu.regs[r_acc2] == 400
    assert cpu.regs[r_get] == 400
    assert cpu.regs[r_hi] == u32(2 * 32767 * 32767)
    assert cpu.regs[r_pos_sat] == INT32_MAX
    assert cpu.regs[0] == 0
    assert cpu.regs[r_neg_sat] == u32(INT32_MIN)
    assert cpu.regs[r_neg_stay] == u32(INT32_MIN)
    assert cpu.mac_acc == INT32_MIN


def test_xapex_mac_set_sign_extension() -> None:
    """Verify `mac.set` sign-extends Bit 31 into negative `mac_acc` rather than unsigned +2^32."""
    cpu = Oracle()
    r_bias, r_p1_a, r_p1_b, r_set, r_acc = 1, 2, 3, 10, 11
    cpu.regs[r_bias] = u32(-100)
    cpu.regs[r_p1_a] = pack_i16(3, 4)
    cpu.regs[r_p1_b] = pack_i16(5, 6)
    cpu.load_words(
        BOOT_ROM_BASE,
        [
            enc_mac(rd=r_set, rs1=r_bias, funct3=MacFunct3.SET),
            enc_mac(rd=r_acc, rs1=r_p1_a, rs2=r_p1_b, funct3=MacFunct3.ACC),
            INSN_EBREAK,
        ],
    )
    cpu.run()
    assert cpu.regs[r_set] == u32(-100)
    assert cpu.regs[r_acc] == u32(-61)
    assert cpu.mac_acc == -61


def test_illegal_instructions_and_misaligned_pc_traps() -> None:
    """Verify illegal encodings, misaligned targets, and exact `mtval`/`mepc`/`mcause` values."""
    cpu = Oracle()
    r_base, r_dst = 1, 2
    cpu.reset(reset_pc=BOOT_ROM_BASE + 2)
    assert cpu.step().trap_cause == TrapCause.INSN_MISALIGNED
    assert cpu.mepc == BOOT_ROM_BASE
    assert cpu.mtval == BOOT_ROM_BASE + 2
    assert cpu.minstret == 0

    bad_jalr_f3 = enc_i(0, r_base, INVALID_JALR_FUNCT3, r_dst, Opcode.JALR)
    bad_alu_f7 = asm.alu_r(AluFunct3.ADD_SUB, rd=r_dst, rs1=0, rs2=0, funct7=INVALID_FUNCT7)
    bad_mac_f3 = enc_r(Funct7.BASE, 0, 0, INVALID_MAC_FUNCT3, r_dst, Opcode.CUSTOM0)
    bad_mac_f7 = enc_r(Funct7.MULDIV, 0, 0, MacFunct3.ACC, r_dst, Opcode.CUSTOM0)
    bad_misc_f3 = enc_i(0, 0, INVALID_MISC_MEM_FUNCT3, r_dst, Opcode.MISC_MEM)
    bad_zicsr_f3 = asm.csr_reg(RESERVED_ZICSR_FUNCT3, rd=r_dst, csr_addr=CsrAddr.MISA, rs1=0)
    ill = TrapCause.ILLEGAL_INSN
    trap_cases = [
        (asm.branch(BranchFunct3.BEQ, rs1=0, rs2=0, offset=2), 0, TrapCause.INSN_MISALIGNED, BOOT_ROM_BASE + 2),
        (asm.jal(rd=r_dst, offset=2), 0, TrapCause.INSN_MISALIGNED, BOOT_ROM_BASE + 2),
        (asm.jalr(rd=r_dst, rs1=r_base, offset=2), BRAM_BASE, TrapCause.INSN_MISALIGNED, BRAM_BASE + 2),
        (bad_jalr_f3, BRAM_BASE, ill, None),
        (bad_alu_f7, 0, ill, None),
        (bad_mac_f3, 0, ill, None),
        (bad_mac_f7, 0, ill, None),
        (asm.branch(INVALID_BRANCH_FUNCT3, rs1=0, rs2=0, offset=4), 0, ill, None),
        (asm.load(INVALID_FUNCT3, rd=r_dst, rs1=r_base, offset=0), BRAM_BASE, ill, None),
        (asm.store(INVALID_FUNCT3, rs2=r_dst, rs1=r_base, offset=0), BRAM_BASE, ill, None),
        (asm.shift_i(AluFunct3.SLL, rd=r_dst, rs1=0, shamt=0, funct7=Funct7.MULDIV), 0, ill, None),
        (asm.shift_i(AluFunct3.SRL_SRA, rd=r_dst, rs1=0, shamt=0, funct7=Funct7.MULDIV), 0, ill, None),
        (asm.alu_r(AluFunct3.SLL, rd=r_dst, rs1=0, rs2=0, funct7=Funct7.ALT), 0, ill, None),
        (bad_misc_f3, 0, ill, None),
        (SYSTEM_UNKNOWN_PRIV, 0, ill, None),
        (bad_zicsr_f3, 0, ill, None),
        (INVALID_INSN_WORD, 0, ill, None),
    ]
    for insn, base_val, expected_cause, mtval_override in trap_cases:
        _assert_insn_trap(
            cpu,
            insn,
            expected_cause,
            regs={r_base: base_val, r_dst: 0x1234_5678},
            expected_mtval=mtval_override,
        )


def test_run_after_ebreak_trap_dispatch() -> None:
    """Verify `run(stop_on_ebreak=False)` continues stepping inside the trap handler."""
    cpu = Oracle()
    r_handler_ran = 10
    cpu.mtvec = BRAM_BASE
    cpu.load_words(BOOT_ROM_BASE, [INSN_EBREAK])
    cpu.load_words(BRAM_BASE, [asm.alu_i(AluFunct3.ADD_SUB, rd=r_handler_ran, rs1=0, imm=99)])
    cpu.run(max_steps=2, stop_on_ebreak=False)
    assert cpu.halted
    assert cpu.regs[r_handler_ran] == 99


def test_independent_golden_riscv_machine_code() -> None:
    """Verify encoders and Oracle execution against independently hand-assembled RV32IM words."""
    # Canonical 32-bit machine words derived directly from the RISC-V bitfield layout spec
    raw_lui_x1 = 0x1234_50B7       # lui x1, 0x12345
    raw_addi_x2_m1 = 0xFFF0_8113   # addi x2, x1, -1
    raw_sub_x3 = 0x4020_81B3       # sub x3, x1, x2
    raw_sw_x3_m4_x4 = 0xFE32_2E23  # sw x3, -4(x4)
    raw_bne_m16 = 0xFE20_98E3      # bne x1, x2, -16 (sign+bit11+bits10..5+bits4..1)
    raw_beq_p2052 = 0x0000_02E3    # beq x0, x0, +2052 (bit11=1, bits4..1=2)
    raw_jal_x1_m4100 = 0xFFDF_E0EF  # jal x1, -4100 (bit20=1, bits19..12=0xFE, bit11=1)
    raw_jal_x5_p2804 = 0x0050_22EF  # jal x5, +0x2804 (bits19..12=2, bit11=1, bits10..1=2)
    raw_mac_clr_x6 = 0x0020_930B   # mac.clr x6, x1, x2

    assert enc_u(0x1234_5000, rd=1, opcode=Opcode.LUI) == raw_lui_x1
    assert enc_i(-1, rs1=1, funct3=AluFunct3.ADD_SUB, rd=2, opcode=Opcode.OP_IMM) == raw_addi_x2_m1
    assert enc_r(Funct7.ALT, rs2=2, rs1=1, funct3=AluFunct3.ADD_SUB, rd=3, opcode=Opcode.OP) == raw_sub_x3
    assert enc_s(-4, rs2=3, rs1=4, funct3=StoreFunct3.SW) == raw_sw_x3_m4_x4
    assert enc_b(-16, rs2=2, rs1=1, funct3=BranchFunct3.BNE) == raw_bne_m16
    assert enc_b(2052, rs2=0, rs1=0, funct3=BranchFunct3.BEQ) == raw_beq_p2052
    assert enc_j(-4100, rd=1) == raw_jal_x1_m4100
    assert enc_j(0x2804, rd=5) == raw_jal_x5_p2804
    assert enc_mac(rd=6, rs1=1, rs2=2, funct3=MacFunct3.CLR) == raw_mac_clr_x6

    # Execute raw hardcoded machine words directly without using any enc_* helper
    cpu = Oracle(reset_pc=BRAM_BASE)
    cpu.regs[4] = BRAM_BASE + 0x100
    cpu.load_words(BRAM_BASE, [raw_lui_x1, raw_addi_x2_m1, raw_sub_x3, raw_sw_x3_m4_x4])
    cpu.load_words(BRAM_BASE + 0x10, [raw_jal_x5_p2804])
    cpu.load_words(BRAM_BASE + 0x10 + 0x2804, [raw_beq_p2052])
    cpu.load_words(BRAM_BASE + 0x10 + 0x2804 + 2052, [INSN_EBREAK])
    cpu.run()

    assert cpu.regs[1] == 0x1234_5000
    assert cpu.regs[2] == 0x1234_4FFF
    assert cpu.regs[3] == 1
    assert cpu.read_u32(BRAM_BASE + 0xFC) == 1
    assert cpu.regs[5] == BRAM_BASE + 0x14
    assert cpu.halted
    assert cpu.mepc == BRAM_BASE + 0x10 + 0x2804 + 2052

def test_bitfield_immformat_and_isa_codec_helpers() -> None:
    """Verify `BitField` validation, `ImmFormat`/`decode_imm` round-trips, `Counter64`, `AluOp`, and `asm.mac`."""
    with pytest.raises(ValueError):
        BitField(3, 5)
    with pytest.raises(ValueError):
        BitField(32, 0)
    with pytest.raises(ValueError):
        BitField(5, -1)

    f_hi = BitField(31, 24)
    assert f_hi.width == 8
    assert f_hi.mask == 0xFF
    assert f_hi.extract(0xAB00_0000) == 0xAB
    assert f_hi.place(0xAB) == 0xAB00_0000

    i_word = asm.alu_i(AluFunct3.ADD_SUB, rd=1, rs1=2, imm=-123)
    s_word = asm.store(StoreFunct3.SW, rs2=3, rs1=4, offset=-16)
    b_word = asm.branch(BranchFunct3.BNE, rs1=1, rs2=2, offset=-2052)
    u_word = asm.lui(rd=5, upper_bits=0x8000_1000)
    j_word = asm.jal(rd=1, offset=-4100)
    assert decode_imm(i_word) == -123
    assert IMM_I.decode(i_word) == -123
    assert decode_imm(s_word) == -16
    assert IMM_S.decode(s_word) == -16
    assert decode_imm(b_word) == -2052
    assert IMM_B.decode(b_word) == -2052
    assert decode_imm(u_word) == 0x8000_1000
    assert IMM_U.decode(u_word) == 0x8000_1000
    assert decode_imm(j_word) == -4100
    assert IMM_J.decode(j_word) == -4100
    assert decode_imm(asm.alu_r(AluFunct3.ADD_SUB, rd=1, rs1=2, rs2=3)) == 0

    assert AluOp.from_fields(AluFunct3.ADD_SUB, alt=True) == AluOp.SUB
    assert TrapCause.INT_M_TIMER.code == 7
    assert unpack_i16_pair(pack_i16(-12, 34)) == (-12, 34)
    assert asm.mac(rd=6, rs1=1, rs2=2, funct3=MacFunct3.CLR) == enc_mac(rd=6, rs1=1, rs2=2, funct3=MacFunct3.CLR)

    ctr = Counter64(0x1122_3344_5566_7788)
    assert ctr.read_half(hi=False) == 0x5566_7788
    assert ctr.read_half(hi=True) == 0x1122_3344
    ctr.write_half(0xDEAD_BEEF, hi=False)
    ctr.write_half(0xCAFE_BABE, hi=True)
    assert ctr.value == 0xCAFE_BABE_DEAD_BEEF
    ctr.reset(MASK64)
    ctr.tick()
    assert ctr.value == 0
