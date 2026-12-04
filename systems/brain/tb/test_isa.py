"""Unit tests for RISC-V ISA encodings, declarative bitfield codecs, and fixed-width math in `isa.py`.

Purpose:
  Verify `BitField`, `ImmFormat` (`IMM_I`/`IMM_S`/`IMM_B`/`IMM_U`/`IMM_J`),
  `decode_imm`, `Counter64`, `AluOp`, `TrapCause`, `pack_i16`/`unpack_i16_pair`,
  and `enc_*`/`asm.*` instruction builders against independently hand-assembled
  RV32IM/Xapex machine words.

Usage:
  uv run --with pytest pytest -v systems/brain/tb/test_isa.py

Invariants:
  - Encoded words match canonical hand-assembled RV32IM + Xapex hex words bit-for-bit.
  - `ImmFormat.decode()` and `decode_imm()` round-trip negative and large offsets cleanly.
"""

from __future__ import annotations

import pytest
from bus import BRAM_BASE
from isa import (
    IMM_B,
    IMM_I,
    IMM_J,
    IMM_S,
    IMM_U,
    INSN_EBREAK,
    INSN_SIZE_BYTES,
    MASK64,
    AluFunct3,
    AluOp,
    BitField,
    BranchFunct3,
    Counter64,
    Funct7,
    MacFunct3,
    Opcode,
    StoreFunct3,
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
    unpack_i16_pair,
)
from oracle import Oracle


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
    assert cpu.regs[5] == BRAM_BASE + INSN_SIZE_BYTES + 0x10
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
