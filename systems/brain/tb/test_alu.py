"""Cocotb + Verilator hardware testbench for `systems/brain/rtl/core/alu.sv`.

Purpose:
  Verify every RV32I Arithmetic Logic Unit (ALU) and single-cycle barrel shifter
  operation (`ADD`, `SUB`, `SLL`, `SLT`, `SLTU`, `XOR`, `SRL`, `SRA`, `OR`, `AND`),
  the `zero` output flag, and safe `0` output on reserved 4-bit opcodes against
  both an independent mathematical reference and the golden `Oracle` emulator.

Usage:
  source .tools/env.sh
  make -C systems/brain/tb MODULE=test_alu

Invariants:
  - Exhaustively checks all 32 shift amounts (`0..31`) plus upper-bit masking
    (`b[31:5]` ignored) across `SLL`, `SRL`, and `SRA`.
  - Covers signed comparison overflow boundaries (`INT32_MIN - 1`, `0 - INT32_MIN`)
    and verifies zero latch retention across reserved opcodes.
  - Cross-checks 200+ randomized RV32I R-type instructions lockstep against `Oracle.step()`.
"""

from __future__ import annotations

import random
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cocotb
from cocotb.triggers import Timer

BRAIN_SIM_DIR = Path(__file__).resolve().parents[1] / "sim"
if str(BRAIN_SIM_DIR) not in sys.path:
    sys.path.insert(0, str(BRAIN_SIM_DIR))

from oracle import (  # noqa: E402 — sys.path adjusted for repo-local sim package
    BOOT_ROM_BASE,
    F3_ADD_SUB,
    F3_AND,
    F3_OR,
    F3_SLL,
    F3_SLT,
    F3_SLTU,
    F3_SRL_SRA,
    F3_XOR,
    F7_ALT,
    F7_BASE,
    FUNCT3_MASK,
    FUNCT7_MASK,
    INT32_MAX,
    INT32_MIN,
    MASK32,
    OPCODE_MASK,
    OPCODE_OP,
    REG_MASK,
    Oracle,
    s32,
    u32,
)

# ---------------------------------------------------------------------------
# ALU 4-Bit Operation Encodings: {funct7[5], funct3[2:0]}
# ---------------------------------------------------------------------------
ALU_ADD = 0b0000
ALU_SUB = 0b1000
ALU_SLL = 0b0001
ALU_SLT = 0b0010
ALU_SLTU = 0b0011
ALU_XOR = 0b0100
ALU_SRL = 0b0101
ALU_SRA = 0b1101
ALU_OR = 0b0110
ALU_AND = 0b0111

ALL_VALID_OPS = (
    ALU_ADD,
    ALU_SUB,
    ALU_SLL,
    ALU_SLT,
    ALU_SLTU,
    ALU_XOR,
    ALU_SRL,
    ALU_SRA,
    ALU_OR,
    ALU_AND,
)
RESERVED_OPS = (0b1001, 0b1010, 0b1011, 0b1100, 0b1110, 0b1111)

OP_TO_RV32I: dict[int, tuple[int, int]] = {
    ALU_ADD: (F3_ADD_SUB, F7_BASE),
    ALU_SUB: (F3_ADD_SUB, F7_ALT),
    ALU_SLL: (F3_SLL, F7_BASE),
    ALU_SLT: (F3_SLT, F7_BASE),
    ALU_SLTU: (F3_SLTU, F7_BASE),
    ALU_XOR: (F3_XOR, F7_BASE),
    ALU_SRL: (F3_SRL_SRA, F7_BASE),
    ALU_SRA: (F3_SRL_SRA, F7_ALT),
    ALU_OR: (F3_OR, F7_BASE),
    ALU_AND: (F3_AND, F7_BASE),
}

OP_NAMES: dict[int, str] = {
    ALU_ADD: "ADD",
    ALU_SUB: "SUB",
    ALU_SLL: "SLL",
    ALU_SLT: "SLT",
    ALU_SLTU: "SLTU",
    ALU_XOR: "XOR",
    ALU_SRL: "SRL",
    ALU_SRA: "SRA",
    ALU_OR: "OR",
    ALU_AND: "AND",
}

# RV32I R-type bitfield positions and Oracle register slots for lockstep checks
FUNCT7_SHIFT = 25
RS2_SHIFT = 20
RS1_SHIFT = 15
FUNCT3_SHIFT = 12
RD_SHIFT = 7
TEST_RS1 = 1
TEST_RS2 = 2
TEST_RD = 3

PROP_SETTLE_NS = 1
PRNG_SEED = 0xA9E0_0002
RANDOM_VECTOR_COUNT = 1_000
ORACLE_LOCKSTEP_COUNT = 250
BIT_WIDTH = 32
MSB_ONE = 1 << (BIT_WIDTH - 1)
SHIFT_UPPER_BIT5 = 0x0000_0020     # Lowest bit above b[4:0] that shifter hardware must ignore
SHIFT_UPPER_ALL_ONES = 0xFFFF_FFE0  # All ignored upper bits [31:5] set to 1
SHIFT_UPPER_PATTERN = 0xDEAD_BEE0  # Arbitrary non-zero upper bits [31:5] with low 5 bits zero
SIGNED_EDGE_OPERANDS = (
    0,
    1,
    2,
    INT32_MAX - 1,
    INT32_MAX,
    u32(INT32_MIN),
    u32(INT32_MIN + 1),
    MASK32 - 1,
    MASK32,
)


@dataclass(frozen=True)
class AluExpected:
    """Expected 32-bit combinational result and `zero` flag for one ALU evaluation."""

    result: int  # Unsigned 32-bit wrapped/boolean/shifted output [31:0] in 0..2^32-1
    zero: int    # 1-bit zero detector flag (1 when result == 0, else 0)


def expected_alu(op: int, a: int, b: int) -> AluExpected:
    """Compute the independent mathematical 32-bit ALU result and `zero` flag."""
    au = u32(a)
    bu = u32(b)
    shamt = bu & REG_MASK
    if op == ALU_ADD:
        res = u32(au + bu)
    elif op == ALU_SUB:
        res = u32(au - bu)
    elif op == ALU_SLL:
        res = u32(au << shamt)
    elif op == ALU_SLT:
        res = 1 if s32(au) < s32(bu) else 0
    elif op == ALU_SLTU:
        res = 1 if au < bu else 0
    elif op == ALU_XOR:
        res = au ^ bu
    elif op == ALU_SRL:
        res = au >> shamt
    elif op == ALU_SRA:
        # Python `>>` on signed negative ints preserves Sign Bit 31; u32() masks to 32 bits.
        res = u32(s32(au) >> shamt)
    elif op == ALU_OR:
        res = au | bu
    elif op == ALU_AND:
        res = au & bu
    else:
        res = 0
    return AluExpected(result=res, zero=1 if res == 0 else 0)


def encode_r_type(funct7: int, rs2: int, rs1: int, funct3: int, rd: int, opcode: int) -> int:
    """Pack one 32-bit RISC-V R-type machine instruction word."""
    return (
        ((funct7 & FUNCT7_MASK) << FUNCT7_SHIFT)
        | ((rs2 & REG_MASK) << RS2_SHIFT)
        | ((rs1 & REG_MASK) << RS1_SHIFT)
        | ((funct3 & FUNCT3_MASK) << FUNCT3_SHIFT)
        | ((rd & REG_MASK) << RD_SHIFT)
        | (opcode & OPCODE_MASK)
    )


def oracle_alu_eval(op: int, a: int, b: int) -> int:
    """Execute one RV32I R-type ALU instruction on `Oracle` and return `rd_val`."""
    funct3, funct7 = OP_TO_RV32I[op]
    cpu = Oracle(reset_pc=BOOT_ROM_BASE)
    cpu.regs[TEST_RS1] = u32(a)
    cpu.regs[TEST_RS2] = u32(b)
    insn = encode_r_type(
        funct7=funct7,
        rs2=TEST_RS2,
        rs1=TEST_RS1,
        funct3=funct3,
        rd=TEST_RD,
        opcode=OPCODE_OP,
    )
    cpu.load_words(BOOT_ROM_BASE, [insn])
    trace = cpu.step()
    return trace.rd_val


async def drive_and_check(dut: Any, op: int, a: int, b: int, *, check_oracle: bool = False) -> None:
    """Drive `(op, a, b)` onto the DUT, wait combinational settle, and assert exact invariants."""
    au = u32(a)
    bu = u32(b)
    dut.op.value = op
    dut.a.value = au
    dut.b.value = bu
    await Timer(PROP_SETTLE_NS, unit="ns")

    exp = expected_alu(op, au, bu)
    got_res = int(dut.result.value)
    got_zero = int(dut.zero.value)
    label = OP_NAMES.get(op, f"RESERVED(0x{op:x})")

    assert got_res == exp.result, (
        f"{label}(0x{au:08x}, 0x{bu:08x}): got result=0x{got_res:08x}, expected 0x{exp.result:08x}"
    )
    assert got_zero == exp.zero, (
        f"{label}(0x{au:08x}, 0x{bu:08x}): got zero={got_zero}, expected {exp.zero}"
    )
    if check_oracle and op in OP_TO_RV32I:
        oracle_res = oracle_alu_eval(op, au, bu)
        assert got_res == oracle_res, (
            f"{label}(0x{au:08x}, 0x{bu:08x}): DUT 0x{got_res:08x} != Oracle 0x{oracle_res:08x}"
        )


@cocotb.test()
async def test_add_sub_carry_and_overflow_boundaries(dut: Any) -> None:
    """Verify full 32-bit carry ripple, borrow propagation, signed overflow wraps, and `zero` flag."""
    vectors = (
        (ALU_ADD, 0, 0),
        (ALU_ADD, MASK32, 1),
        (ALU_ADD, MASK32, MASK32),
        (ALU_ADD, INT32_MAX, 1),
        (ALU_ADD, u32(INT32_MIN), u32(INT32_MIN)),
        (ALU_ADD, 0xAAAA_AAAA, 0x5555_5556),
        (ALU_SUB, 0, 0),
        (ALU_SUB, 0, 1),
        (ALU_SUB, 1, 0),
        (ALU_SUB, MASK32, MASK32),
        (ALU_SUB, u32(INT32_MIN), 1),
        (ALU_SUB, INT32_MAX, MASK32),
        (ALU_SUB, 0, u32(INT32_MIN)),
        (ALU_SUB, 0x1234_5678, 0x1234_5678),
    )
    for op, a, b in vectors:
        await drive_and_check(dut, op, a, b, check_oracle=True)


@cocotb.test()
async def test_signed_and_unsigned_comparisons(dut: Any) -> None:
    """Exhaustively test `SLT` (`N ^ V`) and `SLTU` (`~C`) across all signed/unsigned edge pairs."""
    for a in SIGNED_EDGE_OPERANDS:
        for b in SIGNED_EDGE_OPERANDS:
            await drive_and_check(dut, ALU_SLT, a, b, check_oracle=True)
            await drive_and_check(dut, ALU_SLTU, a, b, check_oracle=True)


@cocotb.test()
async def test_barrel_shifter_exhaustive(dut: Any) -> None:
    """Test all shift counts 0..31 and high-bit masking across `SLL`, `SRL`, and `SRA`."""
    patterns = (
        0,
        1,
        MSB_ONE,
        MSB_ONE | 1,
        INT32_MAX,
        0xA5A5_5A5A,
        MASK32,
    )
    upper_masks = (0, SHIFT_UPPER_BIT5, SHIFT_UPPER_ALL_ONES, SHIFT_UPPER_PATTERN)
    for op in (ALU_SLL, ALU_SRL, ALU_SRA):
        for val in patterns:
            for shamt in range(BIT_WIDTH):
                await drive_and_check(dut, op, val, shamt, check_oracle=(shamt in (0, 1, 15, 31)))
            for hi in upper_masks:
                for shamt in (0, 1, 7, 16, 31):
                    await drive_and_check(dut, op, val, hi | shamt, check_oracle=True)


@cocotb.test()
async def test_bitwise_logic_and_zero_flag(dut: Any) -> None:
    """Verify `XOR`, `OR`, and `AND` across all 2-bit column combinations and self-cancellation."""
    # Nibbles 0x5 (0101) vs 0x3 (0011) cover every (a_i, b_i) pair in {(0,0),(0,1),(1,0),(1,1)}.
    vectors = (
        (0x5555_5555, 0x3333_3333),
        (MASK32, 0),
        (0xAAAA_5555, 0x5555_AAAA),
        (0x1357_9BDF, 0x1357_9BDF),
        (0, 0),
    )
    for op in (ALU_XOR, ALU_OR, ALU_AND):
        for a, b in vectors:
            await drive_and_check(dut, op, a, b, check_oracle=True)


@cocotb.test()
async def test_reserved_opcodes_safe_zero(dut: Any) -> None:
    """Verify unused 4-bit opcodes drive `result == 0` and `zero == 1` with zero latch retention."""
    for reserved_op in RESERVED_OPS:
        # Drive a non-zero valid result immediately before the reserved opcode to expose latches.
        await drive_and_check(dut, ALU_ADD, 0x1234_5678, 0x0101_0101)
        await drive_and_check(dut, reserved_op, MASK32, 0xAAAA_5555)


@cocotb.test()
async def test_randomized_property_and_oracle_lockstep(dut: Any) -> None:
    """Run seeded randomized `(op, a, b)` checks plus 250 lockstep `Oracle` verifications."""
    rng = random.Random(PRNG_SEED)
    for idx in range(RANDOM_VECTOR_COUNT):
        op = ALL_VALID_OPS[idx % len(ALL_VALID_OPS)]
        a = rng.getrandbits(BIT_WIDTH)
        b = rng.getrandbits(BIT_WIDTH)
        await drive_and_check(dut, op, a, b, check_oracle=(idx < ORACLE_LOCKSTEP_COUNT))
