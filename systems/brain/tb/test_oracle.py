"""Unit tests for RV32IM + Xapex MAC instruction execution and control-flow traps in `oracle.py`.

Purpose:
  Verify RV32I ALU/shift/branch/jump execution, RV32M multiplication and truncating
  division/remainder corner semantics, Xapex dual-16-bit saturating `mac` instructions,
  `StepTrace` payloads, illegal instruction traps, and trap-handler stepping.

Usage:
  uv run --with pytest --with pytest-cov pytest -v \\
    --cov=systems/brain/sim --cov-fail-under=95 \\
    systems/brain/tb/test_isa.py systems/brain/tb/test_bus.py \\
    systems/brain/tb/test_csrs.py systems/brain/tb/test_oracle.py

Invariants:
  - Achieves >=95% line coverage across `systems/brain/sim/` when paired with
    `test_isa.py`, `test_bus.py`, and `test_csrs.py`.
  - Validates RV32M corner semantics (`INT32_MIN / -1`, divide-by-zero) and exact
    RISC-V illegal/misaligned trap causes without mutating destination registers.
"""

from __future__ import annotations

from bus import BOOT_ROM_BASE, BRAM_BASE, SDRAM_BASE
from isa import (
    INSN_EBREAK,
    INSN_FENCE,
    INSN_FENCE_I,
    INSN_SIZE_BYTES,
    INSN_WFI,
    INT32_MAX,
    INT32_MIN,
    UINT32_MAX,
    AluFunct3,
    BranchFunct3,
    CsrAddr,
    Funct7,
    LoadFunct3,
    MacFunct3,
    MulDivFunct3,
    Opcode,
    StoreFunct3,
    SystemFunct3,
    TrapCause,
    asm,
    enc_i,
    enc_mac,
    enc_r,
    pack_i16,
    u32,
)
from oracle import Oracle
from oracle_helpers import TrapCase, assert_insn_trap

INVALID_INSN_WORD = 0xFFFF_FFFF
INVALID_JALR_FUNCT3 = 1
INVALID_BRANCH_FUNCT3 = 2
INVALID_MISC_MEM_FUNCT3 = 2
INVALID_FUNCT3 = 3
INVALID_MAC_FUNCT3 = 7
RESERVED_ZICSR_FUNCT3 = 4
INVALID_FUNCT7 = 0x7F
PRIV_FUNCT12_PROBE = 0x7FF
SYSTEM_UNKNOWN_PRIV = enc_i(PRIV_FUNCT12_PROBE, 0, SystemFunct3.PRIV, 0, Opcode.SYSTEM)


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
    trap_cases = (
        TrapCase(asm.branch(BranchFunct3.BEQ, rs1=0, rs2=0, offset=2), 0, TrapCause.INSN_MISALIGNED, BOOT_ROM_BASE + 2),
        TrapCase(asm.jal(rd=r_dst, offset=2), 0, TrapCause.INSN_MISALIGNED, BOOT_ROM_BASE + 2),
        TrapCase(asm.jalr(rd=r_dst, rs1=r_base, offset=2), BRAM_BASE, TrapCause.INSN_MISALIGNED, BRAM_BASE + 2),
        TrapCase(bad_jalr_f3, BRAM_BASE, ill),
        TrapCase(bad_alu_f7, 0, ill),
        TrapCase(bad_mac_f3, 0, ill),
        TrapCase(bad_mac_f7, 0, ill),
        TrapCase(asm.branch(INVALID_BRANCH_FUNCT3, rs1=0, rs2=0, offset=4), 0, ill),
        TrapCase(asm.load(INVALID_FUNCT3, rd=r_dst, rs1=r_base, offset=0), BRAM_BASE, ill),
        TrapCase(asm.store(INVALID_FUNCT3, rs2=r_dst, rs1=r_base, offset=0), BRAM_BASE, ill),
        TrapCase(asm.shift_i(AluFunct3.SLL, rd=r_dst, rs1=0, shamt=0, funct7=Funct7.MULDIV), 0, ill),
        TrapCase(asm.shift_i(AluFunct3.SRL_SRA, rd=r_dst, rs1=0, shamt=0, funct7=Funct7.MULDIV), 0, ill),
        TrapCase(asm.alu_r(AluFunct3.SLL, rd=r_dst, rs1=0, rs2=0, funct7=Funct7.ALT), 0, ill),
        TrapCase(bad_misc_f3, 0, ill),
        TrapCase(SYSTEM_UNKNOWN_PRIV, 0, ill),
        TrapCase(bad_zicsr_f3, 0, ill),
        TrapCase(INVALID_INSN_WORD, 0, ill),
    )
    for case in trap_cases:
        assert_insn_trap(
            cpu,
            case.insn,
            case.expected_cause,
            regs={r_base: case.base_val, r_dst: 0x1234_5678},
            expected_mtval=case.mtval_override,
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
