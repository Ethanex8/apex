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
  - Cross-checks 250 randomized RV32I R-type instructions lockstep against `Oracle.step()`.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Any

import cocotb
from bus import BOOT_ROM_BASE
from cocotb.triggers import Timer
from isa import (
    INT32_MAX,
    INT32_MIN,
    MASK32,
    SHAMT_MASK,
    XLEN,
    AluFunct3,
    AluOp,
    Funct7,
    asm,
    s32,
    u32,
)
from oracle import Oracle

# ---------------------------------------------------------------------------
# ALU Operation Mapping & Verification Constants
# ---------------------------------------------------------------------------
ALL_VALID_OPS = tuple(AluOp)
RESERVED_OPS = (0b1001, 0b1010, 0b1011, 0b1100, 0b1110, 0b1111)

OP_TO_RV32I: dict[AluOp, tuple[AluFunct3, Funct7]] = {
    AluOp.ADD: (AluFunct3.ADD_SUB, Funct7.BASE),
    AluOp.SUB: (AluFunct3.ADD_SUB, Funct7.ALT),
    AluOp.SLL: (AluFunct3.SLL, Funct7.BASE),
    AluOp.SLT: (AluFunct3.SLT, Funct7.BASE),
    AluOp.SLTU: (AluFunct3.SLTU, Funct7.BASE),
    AluOp.XOR: (AluFunct3.XOR, Funct7.BASE),
    AluOp.SRL: (AluFunct3.SRL_SRA, Funct7.BASE),
    AluOp.SRA: (AluFunct3.SRL_SRA, Funct7.ALT),
    AluOp.OR: (AluFunct3.OR, Funct7.BASE),
    AluOp.AND: (AluFunct3.AND, Funct7.BASE),
}

# Oracle register slots for lockstep verification
TEST_RS1 = 1
TEST_RS2 = 2
TEST_RD = 3
_ALU_ORACLE = Oracle(reset_pc=BOOT_ROM_BASE)

PROP_SETTLE_NS = 1
PRNG_SEED = 0xA9E0_0002
RANDOM_VECTOR_COUNT = 1_000
ORACLE_LOCKSTEP_COUNT = 250
MSB_ONE = 1 << (XLEN - 1)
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
    shamt = bu & SHAMT_MASK
    if op == AluOp.ADD:
        res = u32(au + bu)
    elif op == AluOp.SUB:
        res = u32(au - bu)
    elif op == AluOp.SLL:
        res = u32(au << shamt)
    elif op == AluOp.SLT:
        res = 1 if s32(au) < s32(bu) else 0
    elif op == AluOp.SLTU:
        res = 1 if au < bu else 0
    elif op == AluOp.XOR:
        res = au ^ bu
    elif op == AluOp.SRL:
        res = au >> shamt
    elif op == AluOp.SRA:
        # Python `>>` on signed negative ints preserves Sign Bit 31; u32() masks to 32 bits.
        res = u32(s32(au) >> shamt)
    elif op == AluOp.OR:
        res = au | bu
    elif op == AluOp.AND:
        res = au & bu
    else:
        res = 0
    return AluExpected(result=res, zero=1 if res == 0 else 0)


def oracle_alu_eval(op: AluOp, a: int, b: int) -> int:
    """Execute one RV32I R-type ALU instruction on `Oracle` and return `rd_val`."""
    funct3, funct7 = OP_TO_RV32I[op]
    _ALU_ORACLE.reset(reset_pc=BOOT_ROM_BASE)
    _ALU_ORACLE.regs[TEST_RS1] = u32(a)
    _ALU_ORACLE.regs[TEST_RS2] = u32(b)
    insn = asm.alu_r(funct3, rd=TEST_RD, rs1=TEST_RS1, rs2=TEST_RS2, funct7=funct7)
    _ALU_ORACLE.load_words(BOOT_ROM_BASE, [insn])
    return _ALU_ORACLE.step().rd_val


async def drive_and_check(dut: Any, op: int, a: int, b: int, *, check_oracle: bool = False) -> None:
    """Drive `(op, a, b)` onto the DUT, wait combinational settle, and assert exact invariants."""
    au = u32(a)
    bu = u32(b)
    dut.op.value = int(op)
    dut.a.value = au
    dut.b.value = bu
    await Timer(PROP_SETTLE_NS, unit="ns")

    exp = expected_alu(op, au, bu)
    got_res = int(dut.result.value)
    got_zero = int(dut.zero.value)
    label = op.name if isinstance(op, AluOp) else f"RESERVED(0x{op:x})"

    assert got_res == exp.result, (
        f"{label}(0x{au:08x}, 0x{bu:08x}): got result=0x{got_res:08x}, expected 0x{exp.result:08x}"
    )
    assert got_zero == exp.zero, (
        f"{label}(0x{au:08x}, 0x{bu:08x}): got zero={got_zero}, expected {exp.zero}"
    )
    if check_oracle and isinstance(op, AluOp):
        oracle_res = oracle_alu_eval(op, au, bu)
        assert got_res == oracle_res, (
            f"{label}(0x{au:08x}, 0x{bu:08x}): DUT 0x{got_res:08x} != Oracle 0x{oracle_res:08x}"
        )


@cocotb.test()
async def test_add_sub_carry_and_overflow_boundaries(dut: Any) -> None:
    """Verify full 32-bit carry ripple, borrow propagation, signed overflow wraps, and `zero` flag."""
    vectors = (
        (AluOp.ADD, 0, 0),
        (AluOp.ADD, MASK32, 1),
        (AluOp.ADD, MASK32, MASK32),
        (AluOp.ADD, INT32_MAX, 1),
        (AluOp.ADD, u32(INT32_MIN), u32(INT32_MIN)),
        (AluOp.ADD, 0xAAAA_AAAA, 0x5555_5556),
        (AluOp.SUB, 0, 0),
        (AluOp.SUB, 0, 1),
        (AluOp.SUB, 1, 0),
        (AluOp.SUB, MASK32, MASK32),
        (AluOp.SUB, u32(INT32_MIN), 1),
        (AluOp.SUB, INT32_MAX, MASK32),
        (AluOp.SUB, 0, u32(INT32_MIN)),
        (AluOp.SUB, 0x1234_5678, 0x1234_5678),
    )
    for op, a, b in vectors:
        await drive_and_check(dut, op, a, b, check_oracle=True)


@cocotb.test()
async def test_signed_and_unsigned_comparisons(dut: Any) -> None:
    """Exhaustively test `SLT` (`N ^ V`) and `SLTU` (`~C`) across all signed/unsigned edge pairs."""
    for a in SIGNED_EDGE_OPERANDS:
        for b in SIGNED_EDGE_OPERANDS:
            await drive_and_check(dut, AluOp.SLT, a, b, check_oracle=True)
            await drive_and_check(dut, AluOp.SLTU, a, b, check_oracle=True)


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
    for op in (AluOp.SLL, AluOp.SRL, AluOp.SRA):
        for val in patterns:
            for shamt in range(XLEN):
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
    for op in (AluOp.XOR, AluOp.OR, AluOp.AND):
        for a, b in vectors:
            await drive_and_check(dut, op, a, b, check_oracle=True)


@cocotb.test()
async def test_reserved_opcodes_safe_zero(dut: Any) -> None:
    """Verify unused 4-bit opcodes drive `result == 0` and `zero == 1` with zero latch retention."""
    for reserved_op in RESERVED_OPS:
        # Drive a non-zero valid result immediately before the reserved opcode to expose latches.
        await drive_and_check(dut, AluOp.ADD, 0x1234_5678, 0x0101_0101)
        await drive_and_check(dut, reserved_op, MASK32, 0xAAAA_5555)


@cocotb.test()
async def test_randomized_property_and_oracle_lockstep(dut: Any) -> None:
    """Run seeded randomized `(op, a, b)` checks plus 250 lockstep `Oracle` verifications."""
    rng = random.Random(PRNG_SEED)
    for idx in range(RANDOM_VECTOR_COUNT):
        op = ALL_VALID_OPS[idx % len(ALL_VALID_OPS)]
        a = rng.getrandbits(XLEN)
        b = rng.getrandbits(XLEN)
        await drive_and_check(dut, op, a, b, check_oracle=(idx < ORACLE_LOCKSTEP_COUNT))
